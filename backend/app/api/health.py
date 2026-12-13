from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.container import stt_state, tts_state
from app.providers.embeddings import FastEmbedder

router = APIRouter()


@router.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok"}


def _db_ping(factory) -> bool:
    try:
        with factory() as db:
            db.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def _embedder_state(container) -> str:
    emb = container.embedder
    if not isinstance(emb, FastEmbedder):
        return "ok"
    if emb.loaded:
        return "ok"
    return "unavailable" if container.warm.get("embedder") == "unavailable" else "not_loaded"


@router.get("/readyz")
def readyz(request: Request):
    if _db_ping(request.app.state.session_factory):
        container = request.app.state.container
        return {"db": "ok", "embedder": _embedder_state(container),
                "llm": container.warm.get("llm", "warming"),
                "stt": stt_state(container), "tts": tts_state(container)}
    return JSONResponse(status_code=503, content={"db": "unavailable"})
