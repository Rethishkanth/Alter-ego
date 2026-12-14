"""Settings for the new app. Reads only backend/.env.app (never backend/.env)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[2]

_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def normalize_db_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AE_", env_file=str(BACKEND_DIR / ".env.app"),
                                      extra="ignore")

    APP_ENV: Literal["dev", "test"] = "dev"
    DATABASE_URL: str = "postgresql+psycopg://alterego@127.0.0.1:5433/alterego"
    TEST_DATABASE_URL: str = "postgresql+psycopg://alterego@127.0.0.1:5433/alterego_test"
    ALLOW_PORT_5432: bool = False
    LLM_PROVIDER: Literal["ollama", "fake"] = "ollama"
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    LLM_MODEL: str = "llama3.2:3b"
    OLLAMA_KEEP_ALIVE: str = "30m"
    LLM_TIMEOUT_S: float = 60.0
    LLM_COLD_TIMEOUT_S: float = 180.0
    LLM_JSON_RETRIES: int = 2
    MODELS_DIR: Path = Path("C:/dev/alterego/models")
    CORS_ORIGINS: list[str] = ["http://127.0.0.1:3000", "http://localhost:3000"]
    MAX_UPLOAD_MB: int = 50
    MAX_JSON_MB: int = 60
    MAX_UNCOMPRESSED_MB: int = 200
    MAX_ZIP_MEMBERS: int = 2000
    MAX_COMPRESSION_RATIO: int = 100
    MAX_EVENTS: int = 50000
    MAX_VIDEOS_PER_SESSION: int = 15000
    LOG_LEVEL: str = "INFO"
    EMBEDDER: Literal["fastembed", "hash"] = "fastembed"
    EMBED_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBED_VERSION: int = 1
    EMBED_BATCH: int = 256
    EMBED_THREADS: int = 4
    ALLOW_MODEL_DOWNLOAD: bool = False
    TAG_LLM_MAX: int = 400
    TAG_BATCH_SIZE: int = 15
    KNN_K: int = 7
    KNN_MIN_AGREE: int = 4
    KNN_MIN_SIM: float = 0.35
    PROTOTYPE_MIN_SIM: float = 0.30
    JOB_RUNNER: Literal["queue", "off"] = "queue"
    WARMUP_ON_START: bool = True
    CANDIDATE_K: int = 20
    FINAL_K: int = 5
    MIN_ITEM_SCORE: float = 0.30
    MIN_TOP1_SCORE: float = 0.40
    STRONG_TOP1: float = 0.50
    RELEVANCE_SCORE: float = 0.55  # unfiltered neighbours without a shared word must score this high
    RELATIVE_CUTOFF: float = 0.15
    MAX_PER_CHANNEL: int = 2
    MEMORY_MESSAGES: int = 6
    MAX_ANSWER_WORDS: int = 60
    CHAT_MAX_TOKENS: int = 220
    CHAT_TEMPERATURE: float = 0.6
    REWRITE_MAX_TOKENS: int = 60
    STT_ENGINE: Literal["faster_whisper", "fake", "disabled"] = "faster_whisper"
    STT_MODEL: str = "base"
    STT_COMPUTE_TYPE: str = "int8"
    STT_THREADS: int = 4
    STT_BEAM_SIZE: int = 1
    MAX_AUDIO_S: int = 30
    MAX_AUDIO_BYTES: int = 2_000_000
    TTS_ENGINE: Literal["kokoro", "piper", "null", "fake"] = "kokoro"
    TTS_VOICE: str = "am_michael"
    TTS_SPEED: float = 1.0
    TTS_CACHE_SIZE: int = 64
    PIPER_VOICE: str = "en_US-lessac-medium"

    @model_validator(mode="after")
    def _refuse_port_5432(self) -> Settings:
        if self.ALLOW_PORT_5432:
            return self
        for url in (self.DATABASE_URL, self.TEST_DATABASE_URL):
            parsed = make_url(normalize_db_url(url))
            if parsed.host in _LOCAL_HOSTS and parsed.port in (None, 5432):
                raise ValueError("Refusing port 5432 on this machine (owner's Postgres 18). "
                                 "Use the Docker DB on 5433.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
