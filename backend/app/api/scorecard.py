from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.core.container import Container, get_container
from app.core.deps import get_session_id
from app.core.errors import NotReady
from app.repo.db import get_db
from app.repo.models import Job, Profile, Session
from app.services.scorecard.archetypes import pick_archetype
from app.services.scorecard.captions import build_captions, build_slides
from app.services.scorecard.metrics import compute_metrics, load_events
from app.services.scorecard.render_png import render_card, sanitize_payload

router = APIRouter(prefix="/v1", tags=["scorecard"])

Db = Annotated[DbSession, Depends(get_db)]
SessionId = Annotated[uuid.UUID, Depends(get_session_id)]
Cont = Annotated[Container, Depends(get_container)]

_PUBLIC_KEYS = ("archetype", "metrics", "slides", "headline", "captions_source")


async def _scorecard(db: DbSession, container: Container, session_id: uuid.UUID) -> dict:
    job = db.execute(select(Job).where(Job.session_id == session_id)
                     .order_by(Job.created_at.desc()).limit(1)).scalar_one_or_none()
    profile = db.get(Profile, session_id)
    if job is None or job.status != "ready" or profile is None:
        raise NotReady(detail="latest job is not ready")
    cached = profile.scorecard
    if cached and cached.get("job_id") == str(profile.job_id):
        return cached
    tz = db.get(Session, session_id).timezone
    metrics = compute_metrics(load_events(db, session_id), tz)
    archetype = pick_archetype(metrics)
    slides, headline, source = await build_captions(
        container.llm, metrics, archetype, build_slides(metrics, archetype),
        container.settings.LLM_JSON_RETRIES)
    card = {"metrics": metrics, "archetype": archetype, "slides": slides, "headline": headline,
            "captions_source": source, "job_id": str(profile.job_id)}
    profile.scorecard = card
    db.commit()
    return card


@router.get("/scorecard")
async def get_scorecard(session_id: SessionId, db: Db, container: Cont) -> dict:
    card = await _scorecard(db, container, session_id)
    return {key: card[key] for key in _PUBLIC_KEYS}


@router.get("/scorecard.png")
async def get_scorecard_png(session_id: SessionId, db: Db, container: Cont) -> Response:
    card = await _scorecard(db, container, session_id)
    png = render_card(sanitize_payload(card))
    return Response(content=png, media_type="image/png", headers={
        "Content-Disposition": 'attachment; filename="alterego-wrapped.png"',
        "Cache-Control": "private, no-store"})
