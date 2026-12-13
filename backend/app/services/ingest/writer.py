"""Replace one session's data in a single transaction."""
from __future__ import annotations

import uuid

from sqlalchemy import delete, insert
from sqlalchemy.orm import Session

from app.repo.models import Feedback, Job, Message, Profile, Upload, Video, WatchEvent
from app.services.ingest.cleaning import CleanResult, channel_norm, title_norm


def replace_session_data(db: Session, session_id: uuid.UUID, result: CleanResult,
                         file_sha256: bytes, file_size: int) -> tuple[Upload, Job]:
    try:
        for model in (Feedback, Message, Profile, WatchEvent, Video, Job, Upload):
            db.execute(delete(model).where(model.session_id == session_id))

        aggregates: dict[str, dict] = {}
        for ev in sorted((e for e in result.events if not e.is_removed), key=lambda e: e.watched_at):
            agg = aggregates.get(ev.video_key)
            if agg is None:
                aggregates[ev.video_key] = agg = {"watch_count": 0, "first_watched_at": ev.watched_at}
            agg["watch_count"] += 1
            agg["last_watched_at"] = ev.watched_at
            agg.update(video_id=ev.video_id, title=ev.title, channel=ev.channel, source=ev.source,
                       suspicious=ev.suspicious, is_short=ev.is_short)

        rows = [{
            "session_id": session_id, "video_key": key, "video_id": a["video_id"], "title": a["title"],
            "title_norm": title_norm(a["title"]), "channel": a["channel"],
            "channel_norm": channel_norm(a["channel"]), "source": a["source"], "is_short": a["is_short"],
            "suspicious": a["suspicious"], "watch_count": a["watch_count"],
            "first_watched_at": a["first_watched_at"], "last_watched_at": a["last_watched_at"],
        } for key, a in aggregates.items()]
        key_to_pk: dict[str, int] = {}
        if rows:
            returned = db.execute(insert(Video).returning(Video.id, Video.video_key), rows)
            key_to_pk = {key: pk for pk, key in returned}

        if result.events:
            db.execute(insert(WatchEvent), [{
                "session_id": session_id,
                "video_pk": None if e.is_removed else key_to_pk[e.video_key],
                "watched_at": e.watched_at, "is_removed": e.is_removed,
            } for e in result.events])

        upload = Upload(session_id=session_id, file_sha256=file_sha256, file_size=file_size,
                        entries_seen=result.entries_seen, kept_events=len(result.events),
                        unique_videos=result.unique_videos, removed_events=result.removed_events,
                        dropped=dict(result.dropped), truncated=result.truncated)
        db.add(upload)
        db.flush()
        job = Job(session_id=session_id, upload_id=upload.id, status="queued")
        db.add(job)
        db.commit()
        db.refresh(upload)
        db.refresh(job)
        return upload, job
    except Exception:
        db.rollback()
        raise
