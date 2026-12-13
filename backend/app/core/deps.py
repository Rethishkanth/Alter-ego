from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy import func, update
from sqlalchemy.orm import Session as DbSession

from app.core.errors import SessionInvalid
from app.repo.db import get_db
from app.repo.models import Session


def get_session_id(db: Annotated[DbSession, Depends(get_db)],
                   x_session_id: Annotated[str | None, Header(alias="X-Session-Id")] = None) -> uuid.UUID:
    """Session ownership: the id comes only from the X-Session-Id header."""
    if not x_session_id:
        raise SessionInvalid(detail="missing X-Session-Id")
    try:
        sid = uuid.UUID(x_session_id)
    except ValueError as exc:
        raise SessionInvalid(detail="malformed X-Session-Id") from exc
    result = db.execute(update(Session).where(Session.id == sid).values(last_seen_at=func.now()))
    if result.rowcount == 0:
        db.rollback()
        raise SessionInvalid(detail="unknown session")
    db.commit()
    return sid
