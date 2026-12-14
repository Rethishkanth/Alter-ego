from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.container import Container, get_container, tts_available
from app.core.deps import get_session_id
from app.repo.db import get_db
from app.repo.models import Message
from app.services.chat.orchestrator import handle_turn

router = APIRouter(prefix="/v1/chat", tags=["chat"])

Db = Annotated[DbSession, Depends(get_db)]
SessionId = Annotated[uuid.UUID, Depends(get_session_id)]
Cont = Annotated[Container, Depends(get_container)]


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=500)
    client_msg_id: uuid.UUID


@router.post("")
async def post_chat(body: ChatRequest, session_id: SessionId, db: Db, container: Cont) -> dict:
    turn = await handle_turn(db, container, session_id, body.message, body.client_msg_id)
    return {"message_id": str(turn.message_id), "answer": turn.answer, "intent": turn.intent,
            "grounding": turn.grounding, "citations": turn.citations, "generated_by": turn.generated_by,
            "offer": turn.offer, "tts_available": tts_available(container)}


@router.get("/messages")
def list_messages(session_id: SessionId, db: Db, limit: Annotated[int, Query(ge=1, le=200)] = 50) -> dict:
    rows = db.execute(select(Message).where(Message.session_id == session_id)
                      .order_by(Message.created_at.desc()).limit(limit)).scalars().all()
    return {"messages": [{"id": str(m.id), "role": m.role, "text": m.text, "intent": m.intent,
                          "grounding": m.grounding, "citations": m.citations or [],
                          "generated_by": m.generated_by,
                          "offer": ({"type": m.pending_offer["type"], "topic": m.pending_offer["topic"]}
                                    if m.pending_offer else None), "created_at": m.created_at.isoformat()}
                         for m in reversed(rows)]}
