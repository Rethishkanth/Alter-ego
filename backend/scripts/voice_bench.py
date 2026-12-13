"""Voice benchmark. Usage: python -m scripts.voice_bench (needs the STT/TTS models in AE_MODELS_DIR)."""
import asyncio
import io
import sys
import time
import wave

from app.core.config import get_settings
from app.providers.stt import build_stt
from app.providers.tts import build_tts

TEXT = "You watched thirty nine coding videos. That's about a quarter of everything."


async def run() -> int:
    s = get_settings()
    tts = build_tts(s)
    stt = build_stt(s)
    timings, wav = [], b""
    for _ in range(3):
        t0 = time.perf_counter()
        wav = await tts.synthesize(TEXT)
        timings.append((time.perf_counter() - t0) * 1000)
    with wave.open(io.BytesIO(wav)) as w:
        seconds = w.getnframes() / w.getframerate()
    warm = sorted(timings[1:])[len(timings[1:]) // 2]
    print(f"tts_ms_first={timings[0]:.0f}")
    print(f"tts_ms_warm={warm:.0f}")
    print(f"wav_seconds={seconds:.2f}")
    t0 = time.perf_counter()
    transcript = await stt.transcribe(wav, "audio/wav")
    print(f"stt_ms={(time.perf_counter() - t0) * 1000:.0f}")
    print(f"roundtrip_ok={'coding' in transcript.text.lower()}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run()))
