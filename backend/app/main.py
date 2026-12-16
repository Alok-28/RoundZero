import logging
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.requests import Request

from app.api.config import router as config_router
from app.api.health import router as health_router
from app.api.interviews import router as interviews_router
from app.api.jobs import router as jobs_router
from app.api.profile import router as profile_router
from app.api.progress import router as progress_router
from app.api.reports import router as reports_router
from app.api.resumes import router as resumes_router
from app.api.voice import router as voice_router
from app.core.config import get_settings

# App warnings (for example why a model answer was rejected) go to stdout for the host's logs.
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
settings = get_settings()
logging.getLogger("roundzero").info(
    "Starting: llm=%s model=%s groq_key_set=%s stt=%s tts=%s retrieval=%s",
    settings.llm_provider, settings.groq_model if settings.llm_provider == "groq" else settings.ollama_model,
    bool(settings.groq_api_key), settings.stt_backend, settings.tts_backend, settings.retrieval_backend,
)
app = FastAPI(title="RoundZero API", version="0.1.0")


@app.middleware("http")
async def private_response_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Request-ID"] = str(uuid4())
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
    return response

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    expose_headers=["Retry-After", "X-Request-ID"],
)
app.include_router(health_router, prefix="/api/v1")
app.include_router(config_router, prefix="/api/v1")
app.include_router(profile_router, prefix="/api/v1")
app.include_router(resumes_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")
app.include_router(interviews_router, prefix="/api/v1")
app.include_router(voice_router, prefix="/api/v1")
app.include_router(reports_router, prefix="/api/v1")
app.include_router(progress_router, prefix="/api/v1")
