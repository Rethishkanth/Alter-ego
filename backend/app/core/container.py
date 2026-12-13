from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fastapi import Request

from app.core.config import BACKEND_DIR, Settings
from app.providers.embeddings import Embedder, FastEmbedder, HashEmbedder
from app.providers.fake_handlers import fixture_handler
from app.providers.llm import LLM, FakeLLM, OllamaLLM
from app.providers.stt import STT, DisabledSTT, FakeSTT, build_stt
from app.providers.tts import TTS, FakeTTS, NullTTS, TTSCache, build_tts


@dataclass
class Container:
    settings: Settings
    llm: LLM
    embedder: Embedder
    stt: STT
    tts: TTS
    tts_cache: TTSCache
    runner: Any = None
    session_factory: Any = None
    warm: dict = field(default_factory=lambda: {"llm": "warming", "embedder": "not_loaded",
                                                "stt": "not_loaded", "tts": "not_loaded"})


def build_container(settings: Settings) -> Container:
    if settings.LLM_PROVIDER == "ollama":
        llm: LLM = OllamaLLM(base_url=settings.OLLAMA_BASE_URL, model=settings.LLM_MODEL,
                             keep_alive=settings.OLLAMA_KEEP_ALIVE, timeout_s=settings.LLM_TIMEOUT_S,
                             cold_timeout_s=settings.LLM_COLD_TIMEOUT_S)
    else:
        llm = FakeLLM(handler=fixture_handler(BACKEND_DIR / "evals" / "fixtures" / "test_tags.json"))
    embedder: Embedder
    if settings.EMBEDDER == "hash":
        embedder = HashEmbedder()
    else:
        embedder = FastEmbedder(settings.EMBED_MODEL, settings.MODELS_DIR, threads=settings.EMBED_THREADS,
                                allow_download=settings.ALLOW_MODEL_DOWNLOAD, batch_size=settings.EMBED_BATCH)
    return Container(settings=settings, llm=llm, embedder=embedder, stt=build_stt(settings),
                     tts=build_tts(settings), tts_cache=TTSCache(settings.TTS_CACHE_SIZE))


def stt_state(container: Container) -> str:
    """ok | not_loaded | unavailable | disabled."""
    if isinstance(container.stt, DisabledSTT):
        return "disabled"
    if isinstance(container.stt, FakeSTT) or getattr(container.stt, "loaded", False):
        return "ok"
    return "unavailable" if container.warm.get("stt") == "unavailable" else "not_loaded"


def tts_state(container: Container) -> str:
    if isinstance(container.tts, NullTTS):
        return "disabled"
    if isinstance(container.tts, FakeTTS) or getattr(container.tts, "loaded", False):
        return "ok"
    return "unavailable" if container.warm.get("tts") == "unavailable" else "not_loaded"


def tts_available(container: Container) -> bool:
    return tts_state(container) in ("ok", "not_loaded")


def stt_available(container: Container) -> bool:
    return stt_state(container) in ("ok", "not_loaded")


def get_container(request: Request) -> Container:
    return request.app.state.container
