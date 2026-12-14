from __future__ import annotations

import uuid
from datetime import datetime

from pgvector.sqlalchemy import HALFVEC
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    SmallInteger,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

_UUID_DEFAULT = text("gen_random_uuid()")


class Base(DeclarativeBase):
    pass


def _now_col():
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=_UUID_DEFAULT)


def _session_fk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)


class Session(Base):
    __tablename__ = "sessions"
    id: Mapped[uuid.UUID] = _uuid_pk()
    timezone: Mapped[str] = mapped_column(Text, nullable=False, server_default="UTC")
    created_at: Mapped[datetime] = _now_col()
    last_seen_at: Mapped[datetime] = _now_col()


class Upload(Base):
    __tablename__ = "uploads"
    id: Mapped[uuid.UUID] = _uuid_pk()
    session_id: Mapped[uuid.UUID] = _session_fk()
    file_sha256: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    entries_seen: Mapped[int] = mapped_column(Integer, nullable=False)
    kept_events: Mapped[int] = mapped_column(Integer, nullable=False)
    unique_videos: Mapped[int] = mapped_column(Integer, nullable=False)
    removed_events: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    dropped: Mapped[dict] = mapped_column(JSONB, nullable=False)
    truncated: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = _now_col()


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("status IN ('queued','running','ready','failed')", name="jobs_status_check"),
        Index("jobs_one_active_per_session", "session_id", unique=True,
              postgresql_where=text("status IN ('queued','running')")),
    )
    id: Mapped[uuid.UUID] = _uuid_pk()
    session_id: Mapped[uuid.UUID] = _session_fk()
    upload_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("uploads.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    stage: Mapped[str] = mapped_column(Text, nullable=False, server_default="queued")
    progress: Mapped[float] = mapped_column(Float, nullable=False, server_default="0")
    message: Mapped[str | None] = mapped_column(Text)
    error_code: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    created_at: Mapped[datetime] = _now_col()
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Video(Base):
    __tablename__ = "videos"
    __table_args__ = (
        UniqueConstraint("session_id", "video_key"),
        CheckConstraint("source IN ('youtube','yt_music')", name="videos_source_check"),
        Index("videos_session_idx", "session_id"),
        Index("videos_session_cat", "session_id", "category"),
        Index("videos_session_chan", "session_id", "channel_norm"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[uuid.UUID] = _session_fk()
    video_key: Mapped[str] = mapped_column(Text, nullable=False)
    video_id: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    title_norm: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str | None] = mapped_column(Text)
    channel_norm: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text, nullable=False, server_default="youtube")
    is_short: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    suspicious: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    watch_count: Mapped[int] = mapped_column(Integer, nullable=False)
    first_watched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_watched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    category: Mapped[str | None] = mapped_column(Text)
    mood: Mapped[str | None] = mapped_column(Text)
    tag_source: Mapped[str | None] = mapped_column(Text)
    embed_text: Mapped[str | None] = mapped_column(Text)
    embedding = mapped_column(HALFVEC(384), nullable=True)
    embed_model: Mapped[str | None] = mapped_column(Text)
    embed_version: Mapped[int | None] = mapped_column(SmallInteger)


class WatchEvent(Base):
    __tablename__ = "watch_events"
    __table_args__ = (Index("watch_events_session_time", "session_id", "watched_at"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[uuid.UUID] = _session_fk()
    video_pk: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("videos.id", ondelete="CASCADE"))
    watched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_removed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))


class Profile(Base):
    __tablename__ = "profiles"
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sessions.id", ondelete="CASCADE"), primary_key=True)
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    overview: Mapped[dict] = mapped_column(JSONB, nullable=False)
    persona_card: Mapped[dict] = mapped_column(JSONB, nullable=False)
    persona_source: Mapped[str] = mapped_column(Text, nullable=False)
    scorecard: Mapped[dict | None] = mapped_column(JSONB)
    suggested_questions: Mapped[list] = mapped_column(JSONB, nullable=False)
    prompt_version: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _now_col()


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("role IN ('user','assistant')", name="messages_role_check"),
        Index("messages_session_time", "session_id", "created_at"),
        Index("messages_dedup", "session_id", "client_msg_id", unique=True,
              postgresql_where=text("client_msg_id IS NOT NULL")),
    )
    id: Mapped[uuid.UUID] = _uuid_pk()
    session_id: Mapped[uuid.UUID] = _session_fk()
    role: Mapped[str] = mapped_column(Text, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    client_msg_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    intent: Mapped[str | None] = mapped_column(Text)
    grounding: Mapped[str | None] = mapped_column(Text)
    citations: Mapped[list | None] = mapped_column(JSONB)
    generated_by: Mapped[str | None] = mapped_column(Text)
    llm_model: Mapped[str | None] = mapped_column(Text)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    completion_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    retrieval_top1: Mapped[float | None] = mapped_column(Float)
    # The twin's open offer ("want to know why?"): only the latest message counts; cascades with the session.
    pending_offer: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _now_col()


class Feedback(Base):
    __tablename__ = "feedback"
    __table_args__ = (
        CheckConstraint("rating IN (-1, 1)", name="feedback_rating_check"),
        CheckConstraint("reason IN ('wrong','not_me','boring','unsafe','other')",
                        name="feedback_reason_check"),
    )
    message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("messages.id", ondelete="CASCADE"), primary_key=True)
    session_id: Mapped[uuid.UUID] = _session_fk()
    rating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    comment: Mapped[str | None] = mapped_column(Text)
    prompt_version: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _now_col()
