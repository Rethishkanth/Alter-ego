from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, field_validator
from sqlalchemy import delete, select
from sqlalchemy.orm import Session as DbSession

from app.core.deps import get_session_id
from app.core.timezones import is_valid_zoneinfo, resolve_timezone
from app.repo.db import get_db
from app.repo.models import Job, Session

router = APIRouter(prefix="/v1/sessions", tags=["sessions"])

Db = Annotated[DbSession, Depends(get_db)]
SessionId = Annotated[uuid.UUID, Depends(get_session_id)]


class SessionCreate(BaseModel):
    timezone: str = "UTC"

    @field_validator("timezone")
    @classmethod
    def _valid_tz(cls, value: str) -> str:
        if not is_valid_zoneinfo(value):
            raise ValueError("unknown timezone")
        return value


@router.post("", status_code=201)
def create_session(db: Db, body: SessionCreate | None = None) -> dict:
    tz = resolve_timezone(db, body.timezone if body else "UTC")
    row = Session(timezone=tz)
    db.add(row)
    db.commit()
    return {"session_id": str(row.id), "timezone": row.timezone}


@router.get("/me")
def get_me(session_id: SessionId, db: Db) -> dict:
    row = db.get(Session, session_id)
    job = db.execute(select(Job).where(Job.session_id == session_id)
                     .order_by(Job.created_at.desc()).limit(1)).scalar_one_or_none()
    if job is None:
        state = "empty"
    elif job.status in ("queued", "running"):
        state = "processing"
    else:
        state = job.status  # ready | failed
    return {"session_id": str(session_id), "timezone": row.timezone, "state": state,
            "latest_job_id": str(job.id) if job else None}


@router.delete("/me", status_code=204)
def delete_me(session_id: SessionId, db: Db) -> Response:
    db.execute(delete(Session).where(Session.id == session_id))
    db.commit()
    return Response(status_code=204)
