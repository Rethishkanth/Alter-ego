from __future__ import annotations

import asyncio
import hashlib
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.core.config import Settings
from app.core.container import Container, get_container
from app.core.deps import get_session_id
from app.core.errors import EmptyHistory, InvalidUpload, JobRunning, TooLarge
from app.repo.db import get_db
from app.repo.models import Job, Upload
from app.services.ingest.cleaning import CleanResult, clean_entries
from app.services.ingest.reader import read_history
from app.services.ingest.writer import replace_session_data

router = APIRouter(prefix="/v1/uploads", tags=["uploads"])

Db = Annotated[DbSession, Depends(get_db)]
SessionId = Annotated[uuid.UUID, Depends(get_session_id)]
Cont = Annotated[Container, Depends(get_container)]

_MIB = 1024 * 1024
_CHUNK = _MIB


def _active_job(db: DbSession, session_id: uuid.UUID) -> bool:
    stmt = select(Job.id).where(Job.session_id == session_id, Job.status.in_(("queued", "running")))
    return db.execute(stmt.limit(1)).first() is not None


def _latest_ready_upload(db: DbSession, session_id: uuid.UUID, digest: bytes) -> tuple[Upload, Job] | None:
    upload = db.execute(select(Upload).where(Upload.session_id == session_id)
                        .order_by(Upload.created_at.desc()).limit(1)).scalar_one_or_none()
    if upload is None or bytes(upload.file_sha256) != digest:
        return None
    job = db.execute(select(Job).where(Job.upload_id == upload.id)
                     .order_by(Job.created_at.desc()).limit(1)).scalar_one_or_none()
    if job is None or job.status != "ready":
        return None
    return upload, job


def _stats(upload: Upload) -> dict:
    return {"entries_seen": upload.entries_seen, "kept_events": upload.kept_events,
            "unique_videos": upload.unique_videos, "removed_events": upload.removed_events,
            "dropped": dict(upload.dropped), "truncated": upload.truncated}


def _parse(data: bytes, filename: str | None, s: Settings) -> CleanResult:
    entries = read_history(data, filename, s)
    return clean_entries(entries, s.MAX_EVENTS)


def _write(factory, session_id: uuid.UUID, result: CleanResult, digest: bytes, size: int):
    with factory() as db:
        try:
            return replace_session_data(db, session_id, result, digest, size)
        except IntegrityError as exc:
            raise JobRunning(detail="active job unique index violated") from exc


@router.post("")
async def create_upload(request: Request, session_id: SessionId, db: Db, container: Cont):
    s = container.settings
    factory = request.app.state.session_factory
    if await asyncio.to_thread(_active_job, db, session_id):
        raise JobRunning(detail="upload rejected: job active")
    limit = s.MAX_UPLOAD_MB * _MIB
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit + _MIB:
        raise TooLarge(detail="content-length over limit")
    form = await request.form()
    file = form.get("file")
    if file is None or not hasattr(file, "read"):
        raise InvalidUpload(detail="missing file field")
    filename = getattr(file, "filename", None)
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise TooLarge(detail="upload exceeded limit while reading")
        chunks.append(chunk)
    data = b"".join(chunks)
    digest = hashlib.sha256(data).digest()

    reused = await asyncio.to_thread(_latest_ready_upload, db, session_id, digest)
    if reused is not None:
        upload, job = reused
        return JSONResponse(status_code=200, content={
            "upload_id": str(upload.id), "job_id": str(job.id), "reused": True, "stats": _stats(upload)})

    result = await asyncio.to_thread(_parse, data, filename, s)
    if len(result.events) == 0:
        raise EmptyHistory(detail="no kept events after cleaning")
    upload, job = await asyncio.to_thread(_write, factory, session_id, result, digest, len(data))
    if container.runner is not None:
        container.runner.enqueue(job.id)
    return JSONResponse(status_code=202, content={
        "upload_id": str(upload.id), "job_id": str(job.id), "reused": False, "stats": _stats(upload)})
