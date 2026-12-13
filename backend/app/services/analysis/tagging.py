"""Category and mood tagging: LLM for the most-watched, kNN propagation and prototypes for the rest."""
from __future__ import annotations

import logging
import uuid
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import LLMBadOutput, LLMUnavailable
from app.prompts.tagging import TAGGING_SYSTEM, build_tagging_user
from app.providers.embeddings import Embedder
from app.providers.llm import LLM
from app.providers.llm_json import generate_json
from app.repo.db import session_scope
from app.repo.models import Video
from app.taxonomy import CATEGORIES, MOODS, PROTOTYPES

logger = logging.getLogger("app.analysis.tagging")


class TagItem(BaseModel):
    i: int
    category: str
    mood: str


class TagBatch(BaseModel):
    items: list[TagItem]


@dataclass(frozen=True)
class TagCandidate:
    id: int
    title: str
    channel: str | None


def chunk(seq: Sequence, size: int) -> list[Sequence]:
    return [seq[i:i + size] for i in range(0, len(seq), size)]


def make_check(expected: int) -> Callable[[BaseModel], list[str]]:
    def check(obj: BaseModel) -> list[str]:
        problems: list[str] = []
        items = obj.items  # type: ignore[attr-defined]
        if len(items) != expected:
            problems.append(f"expected {expected} items, got {len(items)}")
        seen: set[int] = set()
        for it in items:
            if it.i < 0 or it.i >= expected:
                problems.append(f"index {it.i} out of range")
            elif it.i in seen:
                problems.append(f"duplicate index {it.i}")
            seen.add(it.i)
            if it.category not in CATEGORIES:
                problems.append(f"unknown category {it.category!r}")
            if it.mood not in MOODS:
                problems.append(f"unknown mood {it.mood!r}")
        return problems
    return check


@dataclass
class LLMTagResult:
    tags: dict[int, tuple[str, str]]
    batches_failed: int = 0
    llm_unavailable: bool = False


async def tag_batches(llm: LLM, candidates: Sequence[TagCandidate], *, batch_size: int, retries: int,
                      progress: Callable[[int, int], None] | None = None) -> LLMTagResult:
    """Pure of the DB. Never raises for LLM problems."""
    result = LLMTagResult(tags={})
    batches = chunk(list(candidates), batch_size)
    for n, batch in enumerate(batches):
        user = build_tagging_user([(i, c.title, c.channel) for i, c in enumerate(batch)])
        try:
            obj, _, _ = await generate_json(llm, system=TAGGING_SYSTEM, user=user, schema=TagBatch,
                                            retries=retries, max_tokens=60 * len(batch) + 100,
                                            temperature=0.0, check=make_check(len(batch)))
        except LLMBadOutput:
            result.batches_failed += 1
            continue
        except LLMUnavailable:
            result.llm_unavailable = True
            break
        for it in obj.items:  # type: ignore[attr-defined]
            result.tags[batch[it.i].id] = (it.category, it.mood)
        if progress:
            progress(n + 1, len(batches))
    if result.batches_failed:
        logger.warning("tag_batches_failed=%d", result.batches_failed)
    return result


def mark_suspicious(db: Session, session_id: uuid.UUID) -> int:
    res = db.execute(update(Video).where(Video.session_id == session_id, Video.suspicious.is_(True))
                     .values(category="other", mood="neutral", tag_source="suspicious"))
    return res.rowcount


def llm_candidates(db: Session, session_id: uuid.UUID, limit: int) -> list[TagCandidate]:
    rows = db.execute(select(Video.id, Video.title, Video.channel)
                      .where(Video.session_id == session_id, Video.suspicious.is_(False),
                             Video.tag_source.is_(None))
                      .order_by(Video.watch_count.desc(), Video.last_watched_at.desc()).limit(limit)).all()
    return [TagCandidate(r[0], r[1], r[2]) for r in rows]


async def run_llm_tagging(factory: sessionmaker[Session], llm: LLM, settings: Settings,
                          session_id: uuid.UUID,
                          progress: Callable[[int, int], None] | None = None) -> LLMTagResult:
    import asyncio

    def _prepare() -> list[TagCandidate]:
        with session_scope(factory) as db:
            mark_suspicious(db, session_id)
            return llm_candidates(db, session_id, settings.TAG_LLM_MAX)

    candidates = await asyncio.to_thread(_prepare)
    result = await tag_batches(llm, candidates, batch_size=settings.TAG_BATCH_SIZE,
                               retries=settings.LLM_JSON_RETRIES, progress=progress)

    def _write() -> None:
        with session_scope(factory) as db:
            for vid, (cat, mood) in result.tags.items():
                db.execute(update(Video).where(Video.id == vid, Video.session_id == session_id)
                           .values(category=cat, mood=mood, tag_source="llm"))

    await asyncio.to_thread(_write)
    return result


# ---- pure helpers -------------------------------------------------------------------------------

def knn_label(sims: np.ndarray, labels: Sequence[str], k: int, min_agree: int,
              min_sim: float) -> str | None:
    """sims: cosine similarity to each labelled video. Majority of the k nearest, if confident."""
    if len(labels) == 0:
        return None
    top = np.argsort(-sims)[:k]
    counts = Counter(labels[i] for i in top)
    label, agree = counts.most_common(1)[0]
    if agree < min_agree:
        return None
    mean_sim = float(np.mean([sims[i] for i in top if labels[i] == label]))
    return label if mean_sim >= min_sim else None


def prototype_label(vec: np.ndarray, proto_matrix: np.ndarray, keys: Sequence[str],
                    min_sim: float) -> str | None:
    sims = proto_matrix @ vec
    best = int(np.argmax(sims))
    return keys[best] if float(sims[best]) >= min_sim else None


def propagate_tags(factory: sessionmaker[Session], embedder: Embedder, settings: Settings,
                   session_id: uuid.UUID) -> dict[str, int]:
    """Tag still-untagged videos by kNN over llm-tagged ones, then prototypes, then fallback."""
    cat_keys = list(CATEGORIES)
    mood_keys = list(MOODS)
    cat_protos = embedder.embed([PROTOTYPES[k] for k in cat_keys])
    mood_protos = embedder.embed([PROTOTYPES[k] for k in mood_keys])
    counts = {"knn": 0, "prototype": 0, "fallback": 0}
    with session_scope(factory) as db:
        rows = db.execute(select(Video.id, Video.category, Video.mood, Video.tag_source, Video.embedding)
                          .where(Video.session_id == session_id, Video.embedding.is_not(None))).all()
        labelled = [r for r in rows if r[3] == "llm"]
        untagged = [r for r in rows if r[3] is None]
        all_untagged = db.execute(select(Video.id).where(Video.session_id == session_id,
                                                         Video.tag_source.is_(None))).scalars().all()
        if labelled:
            mat = np.vstack([np.asarray(r[4], dtype=np.float32) for r in labelled])
            mat /= np.maximum(np.linalg.norm(mat, axis=1, keepdims=True), 1e-9)
            cats = [r[1] for r in labelled]
            moods = [r[2] for r in labelled]
        done: set[int] = set()
        for r in untagged:
            vec = np.asarray(r[4], dtype=np.float32)
            vec = vec / max(float(np.linalg.norm(vec)), 1e-9)
            cat = mood = None
            if labelled:
                sims = mat @ vec
                cat = knn_label(sims, cats, settings.KNN_K, settings.KNN_MIN_AGREE, settings.KNN_MIN_SIM)
                mood = knn_label(sims, moods, settings.KNN_K, settings.KNN_MIN_AGREE, settings.KNN_MIN_SIM)
            src: set[str] = set()
            if cat is not None:
                src.add("knn")
            if mood is not None:
                src.add("knn")
            if cat is None:
                cat = prototype_label(vec, cat_protos, cat_keys, settings.PROTOTYPE_MIN_SIM)
                if cat is not None:
                    src.add("prototype")
            if mood is None:
                mood = prototype_label(vec, mood_protos, mood_keys, settings.PROTOTYPE_MIN_SIM)
                if mood is not None:
                    src.add("prototype")
            source = "knn" if "knn" in src else "prototype" if "prototype" in src else "fallback"
            db.execute(update(Video).where(Video.id == r[0]).values(
                category=cat or "other", mood=mood or "neutral", tag_source=source))
            counts[source] += 1
            done.add(r[0])
        # untagged videos that have no embedding (should not happen) get the fallback
        for vid in all_untagged:
            if vid not in done:
                db.execute(update(Video).where(Video.id == vid).values(
                    category="other", mood="neutral", tag_source="fallback"))
                counts["fallback"] += 1
    return counts
