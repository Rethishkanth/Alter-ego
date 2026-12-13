"""Speech-to-text providers. faster-whisper on CPU; audio stays in memory; transcripts are never logged."""
from __future__ import annotations

import asyncio
import io
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.core.config import Settings
from app.core.errors import InvalidAudio, NoSpeech, STTUnavailable, TooLarge

logger = logging.getLogger("app.stt")


@dataclass(frozen=True)
class Transcript:
    text: str
    duration_s: float
    language: str | None


class STT(Protocol):
    name: str

    async def transcribe(self, audio: bytes, mime: str) -> Transcript: ...


def validate_audio(data: bytes, s: Settings) -> str:
    """Return the detected container kind from magic bytes. The client MIME/filename is ignored."""
    if len(data) > s.MAX_AUDIO_BYTES:
        raise TooLarge("That recording is too large.", detail=f"audio bytes={len(data)}")
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    if data[:4] == b"OggS":
        return "ogg"
    if data[4:8] == b"ftyp":
        return "mp4"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data[:3] == b"ID3" or (len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xF0) == 0xF0):
        return "mp3"
    raise InvalidAudio(detail="unknown audio magic bytes")


class FasterWhisperSTT:
    name = "faster_whisper"

    def __init__(self, model: str, models_dir: Path, *, compute_type: str = "int8", threads: int = 4,
                 beam_size: int = 1, max_audio_s: int = 30, allow_download: bool = False):
        self.model_name = model
        self.models_dir = Path(models_dir)
        self.download_root = self.models_dir / "whisper"
        self.compute_type = compute_type
        self.threads = threads
        self.beam_size = beam_size
        self.max_audio_s = max_audio_s
        self.allow_download = allow_download
        self._model = None
        self._lock = threading.Lock()
        self._sem: asyncio.Semaphore | None = None

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        with self._lock:
            if self._model is not None:
                return
            try:
                from faster_whisper import WhisperModel

                self.download_root.mkdir(parents=True, exist_ok=True)
                self._model = WhisperModel(
                    self.model_name, device="cpu", compute_type=self.compute_type, cpu_threads=self.threads,
                    download_root=str(self.download_root), local_files_only=not self.allow_download)
            except Exception as err:
                kind = type(err).__name__
                logger.warning("stt load failed: %s", kind)
                raise STTUnavailable(detail=f"whisper load failed: {kind}") from err

    def _run(self, audio: bytes) -> Transcript:
        self.load()
        try:
            segments, info = self._model.transcribe(io.BytesIO(audio), beam_size=self.beam_size,
                                                    vad_filter=True)
            text = " ".join(seg.text.strip() for seg in segments).strip()
        except Exception as err:
            raise InvalidAudio(detail=f"whisper decode failed: {type(err).__name__}") from err
        if info.duration > self.max_audio_s + 0.5:
            raise InvalidAudio("That recording is too long.", detail=f"duration={info.duration:.1f}s")
        if not text:
            raise NoSpeech()
        return Transcript(text=text, duration_s=float(info.duration),
                          language=getattr(info, "language", None))

    async def transcribe(self, audio: bytes, mime: str) -> Transcript:
        if self._sem is None:
            self._sem = asyncio.Semaphore(1)
        async with self._sem:
            return await asyncio.to_thread(self._run, audio)


class FakeSTT:
    name = "fake"

    def __init__(self, text: str = "how many coding videos did I watch", error: Exception | None = None):
        self.text = text
        self.error = error
        self.calls = 0

    async def transcribe(self, audio: bytes, mime: str) -> Transcript:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return Transcript(self.text, 2.0, "en")


class DisabledSTT:
    name = "disabled"

    async def transcribe(self, audio: bytes, mime: str) -> Transcript:
        raise STTUnavailable(detail="stt disabled")


def build_stt(s: Settings, *, allow_download: bool | None = None) -> STT:
    if s.STT_ENGINE == "fake":
        return FakeSTT()
    if s.STT_ENGINE == "disabled":
        return DisabledSTT()
    download = s.ALLOW_MODEL_DOWNLOAD if allow_download is None else allow_download
    return FasterWhisperSTT(s.STT_MODEL, s.MODELS_DIR, compute_type=s.STT_COMPUTE_TYPE,
                            threads=s.STT_THREADS, beam_size=s.STT_BEAM_SIZE,
                            max_audio_s=s.MAX_AUDIO_S, allow_download=download)
