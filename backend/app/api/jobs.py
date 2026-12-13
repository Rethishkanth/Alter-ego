from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import update
from sqlalchemy.orm import Session as DbSession

from app.core.container import Container, get_container
from app.core.deps import get_session_id
from app.core.errors import AppError, NotFound
from app.repo.db import get_db
from app.repo.models import Job

router = APIRouter(prefix="/v1/jobs", tags=["jobs"])

Db = Annotated[DbSession, Depends(get_db)]
SessionId = Annotated[uuid.UUID, Depends(get_session_id)]
Cont = Annotated[Container, Depends(get_container)]


class JobNotFailed(AppError):
    code, http_status, retryable = "JOB_NOT_FAILED", 409, False
    user_message = "Only a failed analysis can be retried."


_FAILED_MESSAGES = {
    "EMBEDDING_FAILED": "We could not index your videos. Please retry.",
    "SERVER_RESTARTED": "The server restarted while analysing. Please retry.",
}


def _payload(job: Job) -> dict:
    error = None
    if job.status == "failed":
        code = job.error_code or "INTERNAL"
        error = {"code": code, "message": _FAILED_MESSAGES.get(
            code, "Something went wrong while analysing your history. Please retry.")}
    return {"job_id": str(job.id), "status": job.status, "stage": job.stage, "progress": job.progress,
            "message": job.message, "error": error,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "finished_at": job.finished_at.isoformat() if job.finished_at else None}


def _own_job(db: DbSession, job_id: uuid.UUID, session_id: uuid.UUID) -> Job:
    job = db.get(Job, job_id)
    if job is None or job.session_id != session_id:
        raise NotFound(detail="job not found for session")
    return job


@router.get("/{job_id}")
def get_job(job_id: uuid.UUID, session_id: SessionId, db: Db) -> dict:
    return _payload(_own_job(db, job_id, session_id))


@router.post("/{job_id}/retry")
def retry_job(job_id: uuid.UUID, session_id: SessionId, db: Db, container: Cont) -> JSONResponse:
    job = _own_job(db, job_id, session_id)
    if job.status != "failed":
        raise JobNotFailed(detail=f"job status is {job.status}")
    db.execute(update(Job).where(Job.id == job_id).values(
        status="queued", stage="queued", progress=0.0, message="Waiting to start...", error_code=None,
        attempts=Job.attempts + 1, started_at=None, finished_at=None))
    db.commit()
    db.refresh(job)
    if container.runner is not None:
        container.runner.enqueue(job_id)
    return JSONResponse(status_code=202, content=_payload(job))
