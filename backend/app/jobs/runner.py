"""In-process job runner: one queue, one consumer."""
from __future__ import annotations

import asyncio
import logging
import uuid

from sqlalchemy import func, update

from app.core.container import Container
from app.repo.db import session_scope
from app.repo.models import Job
from app.services.analysis.pipeline import run_job

__all__ = ["JobRunner", "run_job"]

logger = logging.getLogger("app.jobs")


class JobRunner:
    def __init__(self, container: Container):
        self.container = container
        self.queue: asyncio.Queue[uuid.UUID] = asyncio.Queue()
        self._task: asyncio.Task | None = None

    def enqueue(self, job_id: uuid.UUID) -> None:
        self.queue.put_nowait(job_id)

    def mark_stale_failed(self) -> int:
        with session_scope(self.container.session_factory) as db:
            res = db.execute(update(Job).where(Job.status.in_(("queued", "running"))).values(
                status="failed", error_code="SERVER_RESTARTED", finished_at=func.now(),
                message="The server restarted while analysing. Please retry."))
            return res.rowcount

    async def start(self) -> None:
        n = await asyncio.to_thread(self.mark_stale_failed)
        if n:
            logger.warning("stale_jobs_marked_failed count=%d", n)
        self._task = asyncio.create_task(self._consume())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _consume(self) -> None:
        while True:
            job_id = await self.queue.get()
            try:
                await run_job(job_id, self.container)
            except Exception:
                logger.exception("job runner crashed on a job")
