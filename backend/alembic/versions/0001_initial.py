"""initial schema with pgvector

Revision ID: 0001
Revises:
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

_UPGRADE_SQL = [
    "CREATE EXTENSION IF NOT EXISTS vector",
    "CREATE EXTENSION IF NOT EXISTS pgcrypto",
    """CREATE TABLE sessions (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      timezone text NOT NULL DEFAULT 'UTC',
      created_at timestamptz NOT NULL DEFAULT now(),
      last_seen_at timestamptz NOT NULL DEFAULT now())""",
    """CREATE TABLE uploads (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
      file_sha256 bytea NOT NULL, file_size integer NOT NULL,
      entries_seen integer NOT NULL, kept_events integer NOT NULL, unique_videos integer NOT NULL,
      removed_events integer NOT NULL DEFAULT 0, dropped jsonb NOT NULL, truncated integer NOT NULL DEFAULT 0,
      created_at timestamptz NOT NULL DEFAULT now())""",
    """CREATE TABLE jobs (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
      upload_id uuid NOT NULL REFERENCES uploads(id) ON DELETE CASCADE,
      status text NOT NULL CONSTRAINT jobs_status_check CHECK (status IN ('queued','running','ready','failed')),
      stage text NOT NULL DEFAULT 'queued', progress real NOT NULL DEFAULT 0, message text,
      error_code text, attempts smallint NOT NULL DEFAULT 0,
      created_at timestamptz NOT NULL DEFAULT now(), started_at timestamptz,
      heartbeat_at timestamptz, finished_at timestamptz)""",
    "CREATE UNIQUE INDEX jobs_one_active_per_session ON jobs (session_id) WHERE status IN ('queued','running')",
    """CREATE TABLE videos (
      id bigserial PRIMARY KEY,
      session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
      video_key text NOT NULL,
      video_id text, title text NOT NULL, title_norm text NOT NULL,
      channel text, channel_norm text,
      source text NOT NULL DEFAULT 'youtube' CONSTRAINT videos_source_check CHECK (source IN ('youtube','yt_music')),
      is_short boolean NOT NULL DEFAULT false, suspicious boolean NOT NULL DEFAULT false,
      watch_count integer NOT NULL, first_watched_at timestamptz NOT NULL, last_watched_at timestamptz NOT NULL,
      category text, mood text, tag_source text,
      embed_text text, embedding halfvec(384), embed_model text, embed_version smallint,
      UNIQUE (session_id, video_key))""",
    "CREATE INDEX videos_session_idx ON videos (session_id)",
    "CREATE INDEX videos_session_cat ON videos (session_id, category)",
    "CREATE INDEX videos_session_chan ON videos (session_id, channel_norm)",
    """CREATE TABLE watch_events (
      id bigserial PRIMARY KEY,
      session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
      video_pk bigint REFERENCES videos(id) ON DELETE CASCADE,
      watched_at timestamptz NOT NULL, is_removed boolean NOT NULL DEFAULT false)""",
    "CREATE INDEX watch_events_session_time ON watch_events (session_id, watched_at)",
    """CREATE TABLE profiles (
      session_id uuid PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
      job_id uuid NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
      overview jsonb NOT NULL, persona_card jsonb NOT NULL, persona_source text NOT NULL,
      scorecard jsonb, suggested_questions jsonb NOT NULL, prompt_version text NOT NULL,
      created_at timestamptz NOT NULL DEFAULT now())""",
    """CREATE TABLE messages (
      id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
      role text NOT NULL CONSTRAINT messages_role_check CHECK (role IN ('user','assistant')), text text NOT NULL,
      client_msg_id uuid, intent text, grounding text, citations jsonb, generated_by text,
      llm_model text, prompt_tokens integer, completion_tokens integer, latency_ms integer,
      retrieval_top1 real, created_at timestamptz NOT NULL DEFAULT now())""",
    "CREATE INDEX messages_session_time ON messages (session_id, created_at)",
    "CREATE UNIQUE INDEX messages_dedup ON messages (session_id, client_msg_id) WHERE client_msg_id IS NOT NULL",
    """CREATE TABLE feedback (
      message_id uuid PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
      session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
      rating smallint NOT NULL CONSTRAINT feedback_rating_check CHECK (rating IN (-1, 1)),
      reason text CONSTRAINT feedback_reason_check CHECK (reason IN ('wrong','not_me','boring','unsafe','other')),
      comment text, prompt_version text NOT NULL, created_at timestamptz NOT NULL DEFAULT now())""",
]


def upgrade() -> None:
    for stmt in _UPGRADE_SQL:
        op.execute(stmt)


def downgrade() -> None:
    for table in ("feedback", "messages", "profiles", "watch_events", "videos", "jobs", "uploads", "sessions"):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
