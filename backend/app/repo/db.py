from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import normalize_db_url


def make_engine(url: str) -> Engine:
    return create_engine(normalize_db_url(url), pool_pre_ping=True, pool_recycle=300,
                         connect_args={"connect_timeout": 10})


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


SessionLocal = sessionmaker(expire_on_commit=False)  # bound lazily by app startup (bind=...)


def get_db(request: Request) -> Iterator[Session]:
    """One DB session per request, closed in finally."""
    factory = request.app.state.session_factory
    db = factory()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """Commit on success, rollback on error (for background work)."""
    db = factory()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
