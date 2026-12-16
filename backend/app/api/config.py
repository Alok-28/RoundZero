from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(tags=["config"])


class ServerCapabilities(BaseModel):
    """Public, secret-free description of what this server can do, so the UI can adapt."""

    cloud_model: bool
    model_provider: Literal["local", "groq"]
    speech_to_text: Literal["local", "cloud", "off"]
    server_voice: bool
    retrieval: Literal["embeddings", "keyword", "off"]


@router.get("/config", response_model=ServerCapabilities)
def capabilities() -> ServerCapabilities:
    settings = get_settings()
    stt = {"local": "local", "groq": "cloud"}.get(settings.stt_backend, "off")
    retrieval = settings.retrieval_backend if settings.retrieval_backend in {"embeddings", "keyword"} else "off"
    return ServerCapabilities(
        cloud_model=settings.uses_cloud_llm,
        model_provider="groq" if settings.llm_provider == "groq" else "local",
        speech_to_text=stt,  # type: ignore[arg-type]
        server_voice=settings.tts_backend == "kokoro",
        retrieval=retrieval,  # type: ignore[arg-type]
    )
