from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.container import Container, get_container
from app.core.deps import get_session_id
from app.core.errors import NotFound
from app.repo.db import get_db
from app.repo.models import Message

router = APIRouter(prefix="/v1", tags=["voice"])

Db = Annotated[DbSession, Depends(get_db)]
SessionId = Annotated[uuid.UUID, Depends(get_session_id)]
Cont = Annotated[Container, Depends(get_container)]


@router.get("/tts/{message_id}")
async def get_tts(message_id: str, session_id: SessionId, db: Db, container: Cont) -> Response:
    try:
        mid = uuid.UUID(message_id)
    except ValueError as exc:
        raise NotFound() from exc
    msg = db.execute(select(Message).where(Message.id == mid, Message.session_id == session_id)
                     ).scalar_one_or_none()
    if msg is None or msg.role != "assistant":
        raise NotFound()
    text = msg.text
    db.rollback()  # release the connection before the slow synthesis
    tts, cache, s = container.tts, container.tts_cache, container.settings
    key = cache.key(tts.name, tts.voice, s.TTS_SPEED, text)
    wav = cache.get(key)
    if wav is None:
        wav = await tts.synthesize(text)
        cache.put(key, wav)
    return Response(wav, media_type="audio/wav", headers={"Cache-Control": "private, max-age=3600"})
