"""Text-to-speech providers (Kokoro CPU, optional Piper, Null, Fake) plus WAV encoding and an LRU cache."""
from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import re
import threading
import wave
from collections import OrderedDict
from pathlib import Path
from typing import Protocol

import numpy as np

from app.core.config import Settings
from app.core.errors import TTSUnavailable

logger = logging.getLogger("app.tts")


class TTS(Protocol):
    name: str
    voice: str

    async def synthesize(self, text: str) -> bytes: ...


def split_sentences(text: str, max_chars: int = 400) -> list[str]:
    """Split on sentence ends; pack sentences into chunks of at most max_chars (hard-split long ones)."""
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p.strip()]
    chunks: list[str] = []
    for part in parts:
        while len(part) > max_chars:
            cut = part.rfind(" ", 0, max_chars)
            cut = cut if cut > 0 else max_chars
            chunks.append(part[:cut].strip())
            part = part[cut:].strip()
        if not part:
            continue
        if chunks and len(chunks[-1]) + 1 + len(part) <= max_chars and len(part) < max_chars:
            chunks[-1] = f"{chunks[-1]} {part}"
        else:
            chunks.append(part)
    return chunks


def encode_wav(samples: np.ndarray, sample_rate: int) -> bytes:
    """Float samples in -1..1 (clipped) to 16-bit PCM mono WAV."""
    pcm = (np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0) * 32767.0).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


class TTSCache:
    """Narrow LRU cache for the replay button. Key = sha256(engine|voice|speed|text)."""

    def __init__(self, size: int):
        self.size = size
        self._data: OrderedDict[str, bytes] = OrderedDict()

    @staticmethod
    def key(engine: str, voice: str, speed: float, text: str) -> str:
        return hashlib.sha256(f"{engine}|{voice}|{speed}|{text}".encode()).hexdigest()

    def get(self, key: str) -> bytes | None:
        if key not in self._data:
            return None
        self._data.move_to_end(key)
        return self._data[key]

    def put(self, key: str, value: bytes) -> None:
        self._data[key] = value
        self._data.move_to_end(key)
        while len(self._data) > self.size:
            self._data.popitem(last=False)

    def __len__(self) -> int:
        return len(self._data)


class _LoadedTTS:
    """Shared lazy-load and serialisation plumbing."""
    name = ""

    def __init__(self, voice: str, speed: float):
        self.voice = voice
        self.speed = speed
        self._engine = None
        self._lock = threading.Lock()
        self._sem: asyncio.Semaphore | None = None

    @property
    def loaded(self) -> bool:
        return self._engine is not None

    def load(self) -> None:
        raise NotImplementedError

    def _synth_chunk(self, chunk: str) -> tuple[np.ndarray, int]:
        raise NotImplementedError

    def _run(self, text: str) -> bytes:
        self.load()
        chunks = split_sentences(text)
        if not chunks:
            raise TTSUnavailable(detail="empty text")
        try:
            pieces, rate = [], 0
            for chunk in chunks:
                samples, rate = self._synth_chunk(chunk)
                pieces.append(np.asarray(samples, dtype=np.float32).reshape(-1))
            return encode_wav(np.concatenate(pieces), rate)
        except TTSUnavailable:
            raise
        except Exception as err:
            logger.warning("tts synth failed: %s", type(err).__name__)
            raise TTSUnavailable(detail=f"{self.name} synth failed: {type(err).__name__}") from err

    async def synthesize(self, text: str) -> bytes:
        if self._sem is None:
            self._sem = asyncio.Semaphore(1)
        async with self._sem:
            return await asyncio.to_thread(self._run, text)


class KokoroTTS(_LoadedTTS):
    name = "kokoro"

    def __init__(self, models_dir: Path, voice: str = "af_heart", speed: float = 1.0):
        super().__init__(voice, speed)
        self.model_path = Path(models_dir) / "kokoro" / "kokoro-v1.0.int8.onnx"
        self.voices_path = Path(models_dir) / "kokoro" / "voices-v1.0.bin"

    def load(self) -> None:
        with self._lock:
            if self._engine is not None:
                return
            try:
                from kokoro_onnx import Kokoro

                self._engine = Kokoro(str(self.model_path), str(self.voices_path))
            except Exception as err:
                kind = type(err).__name__
                logger.warning("kokoro load failed: %s", kind)
                raise TTSUnavailable(detail=f"kokoro load failed: {kind}") from err

    def _synth_chunk(self, chunk: str) -> tuple[np.ndarray, int]:
        return self._engine.create(chunk, voice=self.voice, speed=self.speed, lang="en-us")


class PiperTTS(_LoadedTTS):
    name = "piper"

    def __init__(self, models_dir: Path, voice: str = "en_US-lessac-medium", speed: float = 1.0):
        super().__init__(voice, speed)
        self.voice_path = Path(models_dir) / "piper" / f"{voice}.onnx"

    def load(self) -> None:
        with self._lock:
            if self._engine is not None:
                return
            try:
                from piper import PiperVoice

                self._engine = PiperVoice.load(str(self.voice_path))
            except Exception as err:
                kind = type(err).__name__
                logger.warning("piper load failed: %s", kind)
                raise TTSUnavailable(detail=f"piper load failed: {kind}") from err

    def _synth_chunk(self, chunk: str) -> tuple[np.ndarray, int]:
        rate = int(self._engine.config.sample_rate)
        parts = [np.frombuffer(c.audio_int16_bytes, dtype=np.int16) for c in self._engine.synthesize(chunk)]
        pcm = np.concatenate(parts) if parts else np.zeros(0, dtype=np.int16)
        return pcm.astype(np.float32) / 32768.0, rate


class NullTTS:
    name = "null"
    voice = ""

    async def synthesize(self, text: str) -> bytes:
        raise TTSUnavailable(detail="tts engine is null")


class FakeTTS:
    name = "fake"

    def __init__(self, voice: str = "fake"):
        self.voice = voice
        self.calls = 0

    async def synthesize(self, text: str) -> bytes:
        self.calls += 1
        return encode_wav(np.zeros(4800, dtype=np.float32), 24000)


def build_tts(s: Settings) -> TTS:
    if s.TTS_ENGINE == "fake":
        return FakeTTS(s.TTS_VOICE)
    if s.TTS_ENGINE == "null":
        return NullTTS()
    if s.TTS_ENGINE == "piper":
        return PiperTTS(s.MODELS_DIR, s.PIPER_VOICE, s.TTS_SPEED)
    return KokoroTTS(s.MODELS_DIR, s.TTS_VOICE, s.TTS_SPEED)
