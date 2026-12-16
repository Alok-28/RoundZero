import asyncio
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import text

from app.core.auth import current_user_id
from app.core.config import get_settings
from app.core.db import get_engine
from app.services.interviews import BUSY_HEADERS, get_interview
from app.voice.stt import (
    STT_GATE,
    AudioTooLong,
    InvalidAudio,
    SpeechUnavailable,
    decode_audio_bounded,
    transcribe_pcm,
)
from app.voice.tts import TTS_GATE, SpeechSynthesisUnavailable, synthesize_question

router = APIRouter(prefix="/interviews", tags=["voice"])
MAX_AUDIO_BYTES = 10 * 1024 * 1024
ALLOWED_MIME = {"audio/webm", "audio/ogg", "audio/mp4", "audio/wav", "audio/x-wav", "audio/mpeg"}


class TranscriptionResponse(BaseModel):
    text: str
    language: str
    duration_seconds: float
    model: str
    session_version: int
    question_id: UUID


class SpeakRequest(BaseModel):
    question_id: UUID


def _release_after_timeout(task: asyncio.Task) -> None:
    try:
        task.result()
    except BaseException:
        pass
    STT_GATE.release()


def _release_tts_after_timeout(task: asyncio.Task) -> None:
    try:
        task.result()
    except BaseException:
        pass
    TTS_GATE.release()


def _owned_question(session_id: UUID, question_id: UUID, user_id: UUID) -> str:
    with get_engine().connect() as db:
        question = db.execute(
            text("""SELECT t.question FROM interview_turns t
                JOIN interview_sessions s ON s.id=t.session_id
                WHERE t.id=:question_id AND t.session_id=:session_id AND s.user_id=:user_id"""),
            {"question_id": question_id, "session_id": session_id, "user_id": user_id},
        ).scalar_one_or_none()
    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")
    return question


@router.post("/{session_id}/audio/transcribe", response_model=TranscriptionResponse)
async def transcribe_answer(
    session_id: UUID,
    request: Request,
    file: UploadFile = File(),
    consent: bool = Form(),
    user_id: UUID = Depends(current_user_id),
) -> TranscriptionResponse:
    if not consent:
        raise HTTPException(status_code=403, detail="Recording consent is required")
    if request.headers.get("content-length"):
        try:
            if int(request.headers["content-length"]) > MAX_AUDIO_BYTES + 16_384:
                raise HTTPException(status_code=413, detail="Audio exceeds 10 MB")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Invalid content length") from exc
    mime = (file.content_type or "").split(";", 1)[0].lower()
    if mime not in ALLOWED_MIME:
        raise HTTPException(status_code=415, detail="Unsupported audio format")

    session = await asyncio.to_thread(get_interview, session_id, user_id)
    if get_settings().stt_backend == "groq" and not session.allow_cloud_processing:
        raise HTTPException(status_code=403, detail="This session has no consent for cloud speech recognition")
    if session.status != "active" or not session.turns or session.turns[-1].answer is not None:
        raise HTTPException(status_code=409, detail="No active question to transcribe")
    if not STT_GATE.acquire(blocking=False):
        raise HTTPException(status_code=503, detail="Speech recognition is busy; retry shortly", headers=BUSY_HEADERS)
    release_now = True
    try:
        try:
            content = await file.read(MAX_AUDIO_BYTES + 1)
        finally:
            await file.close()
        if len(content) > MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail="Audio exceeds 10 MB")
        if not content:
            raise HTTPException(status_code=422, detail="Empty audio upload")

        def process_audio():
            pcm = decode_audio_bounded(content)
            return transcribe_pcm(pcm)

        task = asyncio.create_task(asyncio.to_thread(process_audio))
        try:
            result = await asyncio.wait_for(
                asyncio.shield(task), timeout=get_settings().stt_timeout_seconds
            )
        except (TimeoutError, asyncio.CancelledError) as exc:
            release_now = False
            task.add_done_callback(_release_after_timeout)
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise HTTPException(status_code=503, detail="Speech recognition timed out") from exc
        except AudioTooLong as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except InvalidAudio as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except SpeechUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        if not result.text:
            raise HTTPException(status_code=422, detail="No speech detected; type your answer instead")
        return TranscriptionResponse(
            text=result.text,
            language=result.language,
            duration_seconds=result.duration_seconds,
            model=result.model,
            session_version=session.version,
            question_id=session.turns[-1].id,
        )
    finally:
        if release_now:
            STT_GATE.release()


@router.post("/{session_id}/audio/speak")
async def speak_question(
    session_id: UUID,
    payload: SpeakRequest,
    user_id: UUID = Depends(current_user_id),
) -> Response:
    question = await asyncio.to_thread(_owned_question, session_id, payload.question_id, user_id)
    if not TTS_GATE.acquire(blocking=False):
        raise HTTPException(status_code=503, detail="Voice generation is busy; retry shortly", headers=BUSY_HEADERS)
    release_now = True
    try:
        task = asyncio.create_task(asyncio.to_thread(synthesize_question, question))
        try:
            audio = await asyncio.wait_for(
                asyncio.shield(task), timeout=get_settings().tts_timeout_seconds
            )
        except (TimeoutError, asyncio.CancelledError) as exc:
            release_now = False
            task.add_done_callback(_release_tts_after_timeout)
            if isinstance(exc, asyncio.CancelledError):
                raise
            raise HTTPException(status_code=503, detail="Voice generation timed out") from exc
        except SpeechSynthesisUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return Response(
            content=audio,
            media_type="audio/wav",
            headers={"Cache-Control": "no-store", "Content-Disposition": "inline; filename=question.wav"},
        )
    finally:
        if release_now:
            TTS_GATE.release()
