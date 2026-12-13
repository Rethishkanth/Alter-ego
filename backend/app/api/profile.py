from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.deps import get_session_id
from app.core.errors import NotReady
from app.repo.db import get_db
from app.repo.models import Job, Profile, Session
from app.services.analysis.overview import stats_buckets

router = APIRouter(prefix="/v1", tags=["profile"])

Db = Annotated[DbSession, Depends(get_db)]
SessionId = Annotated[uuid.UUID, Depends(get_session_id)]


@router.get("/profile")
def get_profile(session_id: SessionId, db: Db) -> dict:
    job = db.execute(select(Job).where(Job.session_id == session_id)
                     .order_by(Job.created_at.desc()).limit(1)).scalar_one_or_none()
    profile = db.get(Profile, session_id)
    if job is None or job.status != "ready" or profile is None:
        raise NotReady(detail="latest job is not ready")
    return {"job_id": str(profile.job_id), "overview": profile.overview,
            "persona": profile.persona_card, "persona_source": profile.persona_source,
            "suggested_questions": profile.suggested_questions}


@router.get("/stats")
def get_stats(session_id: SessionId, db: Db,
              by: Annotated[Literal["hour", "weekday", "month", "category", "channel", "mood"],
                            Query()],
              category: str | None = None) -> dict:
    tz = db.get(Session, session_id).timezone
    return {"by": by, "buckets": stats_buckets(db, session_id, tz, by, category)}
