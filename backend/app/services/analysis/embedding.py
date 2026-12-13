"""Embedding stage: one vector per unique video, idempotent by embed_text and version."""
from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable

from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import EmbeddingFailed
from app.providers.embeddings import Embedder
from app.repo.db import session_scope
from app.repo.models import Video
from app.taxonomy import CATEGORIES


def embed_text(title: str, channel: str | None, category: str | None) -> str:
    text = title[:200]
    if channel:
        text += f". Channel: {channel}"
    if category and category != "other" and category in CATEGORIES:
        text += f". Topic: {CATEGORIES[category]}"
    return text


async def embed_session_videos(factory: sessionmaker[Session], embedder: Embedder, settings: Settings,
                                session_id: uuid.UUID,
                                heartbeat: Callable[[int, int], None] | None = None) -> int:
    """Embeds videos whose vector is missing or stale. Returns the number embedded."""

    def _select() -> list[tuple[int, str]]:
        with session_scope(factory) as db:
            rows = db.execute(
                select(Video.id, Video.title, Video.channel, Video.category, Video.embed_text,
                       Video.embed_version, Video.embedding.is_(None))
                .where(Video.session_id == session_id)
                .order_by(Video.watch_count.desc(), Video.last_watched_at.desc())
                .limit(settings.MAX_VIDEOS_PER_SESSION)).all()
        todo = []
        for vid, title, channel, cat, old_text, version, no_vec in rows:
            new_text = embed_text(title, channel, cat)
            if no_vec or version != settings.EMBED_VERSION or old_text != new_text:
                todo.append((vid, new_text))
        return todo

    todo = await asyncio.to_thread(_select)
    total = len(todo)
    done = 0
    for start in range(0, total, settings.EMBED_BATCH):
        batch = todo[start:start + settings.EMBED_BATCH]
        try:
            vectors = await asyncio.to_thread(embedder.embed, [t for _, t in batch])
        except Exception as err:
            kind = type(err).__name__
            raise EmbeddingFailed(detail=f"embedder raised {kind}") from err

        def _write(batch=batch, vectors=vectors) -> None:
            with session_scope(factory) as db:
                for (vid, text), vec in zip(batch, vectors, strict=True):
                    db.execute(update(Video).where(Video.id == vid, Video.session_id == session_id).values(
                        embedding=vec, embed_text=text, embed_model=embedder.model_id,
                        embed_version=settings.EMBED_VERSION))

        await asyncio.to_thread(_write)
        done += len(batch)
        if heartbeat:
            heartbeat(done, total)
    return done
