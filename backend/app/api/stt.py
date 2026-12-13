from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, UploadFile

from app.core.container import Container, get_container
from app.core.deps import get_session_id
from app.providers.stt import validate_audio

router = APIRouter(prefix="/v1", tags=["voice"])

SessionId = Annotated[uuid.UUID, Depends(get_session_id)]
Cont = Annotated[Container, Depends(get_container)]


@router.post("/stt")
async def post_stt(audio: UploadFile, _session_id: SessionId, container: Cont) -> dict:
    s = container.settings
    data = await audio.read(s.MAX_AUDIO_BYTES + 1)
    validate_audio(data, s)
    transcript = await container.stt.transcribe(data, audio.content_type or "")
    return {"text": transcript.text, "duration_s": transcript.duration_s, "language": transcript.language}
