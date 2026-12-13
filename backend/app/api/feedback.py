from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session as DbSession

from app.core.deps import get_session_id
from app.core.errors import NotFound
from app.prompts import PROMPT_VERSION
from app.repo.db import get_db
from app.repo.models import Feedback, Message

router = APIRouter(prefix="/v1/feedback", tags=["feedback"])

Db = Annotated[DbSession, Depends(get_db)]
SessionId = Annotated[uuid.UUID, Depends(get_session_id)]


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: uuid.UUID
    rating: Literal[1, -1]
    reason: Literal["wrong", "not_me", "boring", "unsafe", "other"] | None = None
    comment: str | None = Field(default=None, max_length=300)


@router.post("", status_code=204)
def post_feedback(body: FeedbackRequest, session_id: SessionId, db: Db) -> Response:
    msg = db.get(Message, body.message_id)
    if msg is None or msg.session_id != session_id or msg.role != "assistant":
        raise NotFound(detail="assistant message not found for session")
    values = {"message_id": body.message_id, "session_id": session_id, "rating": body.rating,
              "reason": body.reason, "comment": body.comment, "prompt_version": PROMPT_VERSION}
    stmt = insert(Feedback).values(**values)
    updates = {k: v for k, v in values.items() if k not in ("message_id", "session_id")}
    stmt = stmt.on_conflict_do_update(index_elements=[Feedback.message_id], set_=updates)
    db.execute(stmt)
    db.commit()
    return Response(status_code=204)
