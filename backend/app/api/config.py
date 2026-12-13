from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.container import Container, get_container, stt_available, tts_available

router = APIRouter(prefix="/v1", tags=["config"])

Cont = Annotated[Container, Depends(get_container)]


@router.get("/config")
def get_config(container: Cont) -> dict:
    s = container.settings
    return {"max_upload_mb": s.MAX_UPLOAD_MB, "max_audio_s": s.MAX_AUDIO_S,
            "llm": {"model": s.LLM_MODEL},
            "stt": {"engine": container.stt.name, "available": stt_available(container)},
            "tts": {"engine": container.tts.name, "voice": container.tts.voice,
                    "available": tts_available(container)}}
