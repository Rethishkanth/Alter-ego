"""The analysis pipeline for one job: tagging, embedding, profiling."""
from __future__ import annotations

import asyncio
import logging
import time
import uuid

from sqlalchemy import delete, func, select, update

from app.core.container import Container
from app.core.errors import EmbeddingFailed
from app.prompts import PROMPT_VERSION
from app.repo.db import session_scope
from app.repo.models import Job, Profile, Session, Video
from app.services.analysis.embedding import embed_session_videos
from app.services.analysis.overview import get_overview
from app.services.analysis.persona import build_persona, persona_examples, suggested_questions
from app.services.analysis.tagging import propagate_tags, run_llm_tagging

logger = logging.getLogger("app.analysis.pipeline")


def update_job(factory, job_id: uuid.UUID, **values) -> None:
    with session_scope(factory) as db:
        db.execute(update(Job).where(Job.id == job_id).values(heartbeat_at=func.now(), **values))


async def _uj(factory, job_id, **values) -> None:
    await asyncio.to_thread(update_job, factory, job_id, **values)


async def run_pipeline(job_id: uuid.UUID, container: Container) -> None:
    factory = container.session_factory
    s = container.settings

    def _load():
        with session_scope(factory) as db:
            job = db.get(Job, job_id)
            sess = db.get(Session, job.session_id)
            n = db.execute(select(func.count()).select_from(Video).where(
                Video.session_id == job.session_id)).scalar_one()
            return job.session_id, sess.timezone, n

    session_id, tz, n_videos = await asyncio.to_thread(_load)
    t0 = time.perf_counter()

    # stage 1: tagging (LLM part)
    await _uj(factory, job_id, stage="tagging", progress=0.05, message=f"Tagging {n_videos} videos...")

    result = await run_llm_tagging(
        factory, container.llm, s, session_id,
        progress=lambda d, t: update_job(factory, job_id, progress=0.05 + 0.35 * d / max(t, 1)))
    t_tag = time.perf_counter()
    await _uj(factory, job_id, progress=0.40, message="Tagged videos.")

    # stage 2: embedding, kNN / prototype tagging, re-embed
    await _uj(factory, job_id, stage="embedding", progress=0.40, message=f"Embedding {n_videos} videos...")
    await embed_session_videos(
        factory, container.embedder, s, session_id,
        heartbeat=lambda d, t: update_job(factory, job_id, progress=0.40 + 0.20 * d / max(t, 1)))
    await _uj(factory, job_id, progress=0.60, message="Tagging the rest by similarity...")
    try:
        counts = await asyncio.to_thread(propagate_tags, factory, container.embedder, s, session_id)
    except Exception as err:
        kind = type(err).__name__
        raise EmbeddingFailed(detail=f"propagation failed: {kind}") from err
    await embed_session_videos(factory, container.embedder, s, session_id)
    t_embed = time.perf_counter()
    await _uj(factory, job_id, progress=0.75, message="Embedded videos.")

    # stage 3: profiling
    await _uj(factory, job_id, stage="profiling", progress=0.75, message="Building your profile...")

    def _overview():
        with session_scope(factory) as db:
            ov = get_overview(db, session_id, tz)
            return ov, persona_examples(db, session_id, ov)

    overview, examples = await asyncio.to_thread(_overview)
    card, source = await build_persona(container.llm, overview, examples, s.LLM_JSON_RETRIES)
    questions = suggested_questions(overview)

    def _save():
        with session_scope(factory) as db:
            db.execute(delete(Profile).where(Profile.session_id == session_id))
            db.add(Profile(session_id=session_id, job_id=job_id, overview=overview, persona_card=card,
                           persona_source=source, suggested_questions=questions,
                           prompt_version=PROMPT_VERSION))

    await asyncio.to_thread(_save)
    await _uj(factory, job_id, status="ready", stage="done", progress=1.0, message="Your twin is ready.",
              finished_at=func.now())
    logger.info("job_ready tagging_s=%.1f embedding_s=%.1f total_s=%.1f tag_batches_failed=%d "
                "llm_unavailable=%s tag_counts=%s", t_tag - t0, t_embed - t_tag, time.perf_counter() - t0,
                result.batches_failed, result.llm_unavailable, counts)


async def run_job(job_id: uuid.UUID, container: Container) -> None:
    factory = container.session_factory
    await _uj(factory, job_id, status="running", stage="tagging", progress=0.0, message="Starting...",
              started_at=func.now(), error_code=None)
    try:
        await run_pipeline(job_id, container)
    except Exception as exc:
        code = "EMBEDDING_FAILED" if isinstance(exc, EmbeddingFailed) else "INTERNAL"
        logger.error("job_failed code=%s kind=%s detail=%s", code, type(exc).__name__,
                     getattr(exc, "detail", None), exc_info=exc.__cause__ or exc)
        msg = ("We could not index your videos. Please retry." if code == "EMBEDDING_FAILED"
               else "Something went wrong while analysing your history. Please retry.")
        try:
            await _uj(factory, job_id, status="failed", error_code=code, message=msg,
                      finished_at=func.now())
        except Exception:
            logger.error("could not record job failure")
