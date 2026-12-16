from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://roundzero:roundzero_local_only@localhost:5432/roundzero"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    supabase_url: str = ""
    supabase_anon_key: str = ""
    llm_provider: str = "ollama"
    llm_fallback_provider: str = ""
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    groq_api_key: str = ""
    groq_model: str = ""
    max_concurrent_inference: int = 1
    stt_model: str = "base.en"
    stt_language: str = "en"
    max_concurrent_stt: int = 1
    stt_timeout_seconds: int = 180
    tts_backend: str = "kokoro"  # kokoro | browser (the client speaks questions itself)
    stt_backend: str = "local"  # local (Faster-Whisper) | groq (cloud, needs session consent) | off
    groq_stt_model: str = "whisper-large-v3-turbo"
    retrieval_backend: str = "embeddings"  # embeddings (pgvector + MiniLM) | keyword (PostgreSQL full text) | off
    tts_voice: str = "af_sarah"
    tts_timeout_seconds: int = 120
    max_concurrent_tts: int = 1
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    rag_max_distance: float = 0.55

    @property
    def uses_cloud_llm(self) -> bool:
        return self.llm_provider != "ollama"

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
