from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, feedback, health, jobs, profile, scorecard, sessions, uploads
from app.api import config as config_api
from app.api import stt as stt_api
from app.api import tts as tts_api
from app.core.config import Settings, get_settings
from app.core.container import Container, build_container
from app.core.error_handlers import register_error_handlers
from app.core.logging import RequestContextMiddleware, configure_logging
from app.jobs.runner import JobRunner
from app.providers.embeddings import FastEmbedder
from app.repo.db import make_engine, make_session_factory


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.LOG_LEVEL)
    container = container or build_container(settings)
    engine = make_engine(settings.TEST_DATABASE_URL if settings.APP_ENV == "test" else settings.DATABASE_URL)

    async def _warm_up() -> None:
        container.warm["llm"] = "ok" if await container.llm.warm_up() else "unavailable"
        if isinstance(container.embedder, FastEmbedder):
            try:
                await asyncio.to_thread(container.embedder.load)
                container.warm["embedder"] = "ok"
            except Exception:
                container.warm["embedder"] = "unavailable"
        if hasattr(container.stt, "load"):
            try:
                await asyncio.to_thread(container.stt.load)
                container.warm["stt"] = "ok"
            except Exception:
                container.warm["stt"] = "unavailable"
        if hasattr(container.tts, "load"):
            try:
                await container.tts.synthesize("Hi")
                container.warm["tts"] = "ok"
            except Exception:
                container.warm["tts"] = "unavailable"

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        warm_task = None
        if settings.JOB_RUNNER == "queue":
            container.runner = JobRunner(container)
            await container.runner.start()
        if settings.WARMUP_ON_START:
            warm_task = asyncio.create_task(_warm_up())
        else:
            container.warm["llm"] = "ok"
        yield
        if warm_task:
            warm_task.cancel()
        if container.runner is not None:
            await container.runner.stop()
        engine.dispose()

    app = FastAPI(title="Alter-ego", lifespan=lifespan)
    app.state.container = container
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    container.session_factory = app.state.session_factory

    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(sessions.router)
    app.include_router(uploads.router)
    app.include_router(jobs.router)
    app.include_router(profile.router)
    app.include_router(chat.router)
    app.include_router(feedback.router)
    app.include_router(scorecard.router)
    app.include_router(stt_api.router)
    app.include_router(tts_api.router)
    app.include_router(config_api.router)

    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Session-Id"],
        expose_headers=["X-Request-ID"],
    )
    return app


app = create_app()
