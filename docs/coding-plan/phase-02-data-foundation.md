# Phase 02: Data foundation (new app skeleton, schema, sessions, ingest)

## Goal

Create the new backend package `backend/app/` next to the legacy modules: settings, error envelope, structured logging, SQLAlchemy models, Alembic migration `0001_initial` with pgvector, simplified session ownership (`X-Session-Id`), and an upload route that **validates everything before writing**, applies the cleaning rules, and replaces only the caller's own data in one transaction. Fixes R1, R2 (upload part), B-04, B-05, B-13 (new path), B-20, B-21, B-27, B-29, B-31, B-32, B-35, B-39.

## Prerequisites

- Phase 01 checker verdict has zero FAIL.
- `APPROVED: G-ENV` was given (phase 00). Without it this phase is blocked (see README gate table).
- Docker DB up: `docker compose up -d db` (from the repo root).

## Safety rules for this phase

S1-S11. The new app must refuse a database URL on port 5432. Tests must refuse any database whose name does not end in `_test`. LIVE uploads go only to the new app on `127.0.0.1:8000` backed by the Docker DB on 5433.

## Dependencies (add to `$PY`; pin exact installed versions)

`sqlalchemy`, `psycopg[binary]`, `pgvector`, `alembic`, `numpy`, `ijson`, `python-multipart`, plus the phase-00 runtime basics (`fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `httpx`). Write them, pinned with `==`, into a **new** file `backend/requirements-app.txt` (the legacy `backend/requirements.txt` stays until phase 06). Remove: none.

## Model needed

None. `FakeLLM` is wired into the container but not called in this phase.

---

## Task cards

### P02-T01 Install and pin

`"$PY" -m pip install sqlalchemy "psycopg[binary]" pgvector alembic numpy ijson python-multipart`; then write `backend/requirements-app.txt` with `name==version` lines for every package listed above (use `pip freeze` values). Check `df -h /c /e` before and after; paste both.

### P02-T02 Settings: `backend/app/core/config.py`

`pydantic_settings.BaseSettings` subclass `Settings` with `model_config = SettingsConfigDict(env_prefix="AE_", env_file=str(BACKEND_DIR / ".env.app"), extra="ignore")` where `BACKEND_DIR = Path(__file__).resolve().parents[2]`. It must **never** reference `backend/.env`. Fields and defaults (later phases add fields only through their own task cards):

| Field | Type | Default |
|---|---|---|
| `APP_ENV` | `Literal["dev", "test"]` | `"dev"` |
| `DATABASE_URL` | `str` | `"postgresql+psycopg://alterego@127.0.0.1:5433/alterego"` |
| `TEST_DATABASE_URL` | `str` | `"postgresql+psycopg://alterego@127.0.0.1:5433/alterego_test"` |
| `ALLOW_PORT_5432` | `bool` | `False` |
| `LLM_PROVIDER` | `Literal["ollama", "fake"]` | `"ollama"` |
| `OLLAMA_BASE_URL` | `str` | `"http://127.0.0.1:11434"` |
| `LLM_MODEL` | `str` | `"llama3.2:3b"` |
| `OLLAMA_KEEP_ALIVE` | `str` | `"30m"` |
| `LLM_TIMEOUT_S` / `LLM_COLD_TIMEOUT_S` | `float` | `60.0` / `180.0` |
| `LLM_JSON_RETRIES` | `int` | `2` |
| `MODELS_DIR` | `Path` | `Path("C:/dev/alterego/models")` |
| `CORS_ORIGINS` | `list[str]` | `["http://127.0.0.1:3000", "http://localhost:3000"]` |
| `MAX_UPLOAD_MB` / `MAX_JSON_MB` / `MAX_UNCOMPRESSED_MB` | `int` | `50` / `60` / `200` |
| `MAX_ZIP_MEMBERS` / `MAX_COMPRESSION_RATIO` | `int` | `2000` / `100` |
| `MAX_EVENTS` / `MAX_VIDEOS_PER_SESSION` | `int` | `50000` / `15000` |
| `LOG_LEVEL` | `str` | `"INFO"` |

A `model_validator(mode="after")` raises `ValueError("Refusing port 5432 on this machine (owner's Postgres 18). Use the Docker DB on 5433.")` if `DATABASE_URL` or `TEST_DATABASE_URL` has host `127.0.0.1`, `localhost` or `::1` **and** port 5432 (or no port), unless `ALLOW_PORT_5432` is true. (Inside docker-compose, phase 11 uses host `db` port 5432, which is allowed.) A helper `normalize_db_url(url)` turns `postgres://` and `postgresql://` into `postgresql+psycopg://`. `get_settings()` is `functools.lru_cache`d.

Create `backend/.env.app.example` listing every `AE_` name with its default value (no secrets exist).

### P02-T03 Errors and handlers

Extend `backend/app/core/errors.py` (keep phase-01 classes unchanged) with:

| Class | `code` | HTTP | retryable | user message (short, friendly) |
|---|---|---|---|---|
| `InvalidUpload` | `INVALID_UPLOAD` | 400 | no | "That file doesn't look like a Takeout export (.zip or .json)." |
| `UnsupportedFormat` | `UNSUPPORTED_FORMAT` | 400 | no | "We need the JSON version of your watch history. In Takeout, choose JSON instead of HTML." |
| `TooLarge` | `TOO_LARGE` | 413 | no | "That file is too large." |
| `EmptyHistory` | `EMPTY_HISTORY` | 422 | no | "No watched videos found. Your history may be paused or empty." |
| `SessionInvalid` | `SESSION_INVALID` | 401 | no | "Your session expired. Start again." |
| `NotFound` | `NOT_FOUND` | 404 | no | "Not found." |
| `NotReady` | `NOT_READY` | 409 | yes | "Your twin isn't ready yet." |
| `JobRunning` | `JOB_RUNNING` | 409 | yes | "An analysis is already running." |
| `DBUnavailable` | `DB_UNAVAILABLE` | 503 | yes | "The database is not reachable." |

Create `backend/app/core/error_handlers.py` with `register_error_handlers(app)`:

- `AppError` -> `JSONResponse(status_code=e.http_status, content={"error": {"code", "message": e.user_message, "retryable", "request_id"}})`; log `e.detail` server-side.
- `RequestValidationError` -> 422 `{"error": {"code": "VALIDATION_ERROR", "message": "Some fields are invalid.", "retryable": false, "request_id", "fields": ["body.message", ...]}}` (locations only, never input values).
- `StarletteHTTPException` -> same envelope with `code` `NOT_FOUND` for 404, `METHOD_NOT_ALLOWED` for 405, else `HTTP_<status>`.
- `sqlalchemy.exc.OperationalError` -> `DB_UNAVAILABLE` 503.
- `Exception` -> 500 `INTERNAL` with the generic message; full traceback only in the log.

### P02-T04 Logging: `backend/app/core/logging.py`

- `configure_logging(level)` installs one stdout handler with a JSON formatter: keys `ts, level, logger, msg, request_id` plus any `extra` fields.
- `request_id_var: ContextVar[str]`.
- `RequestContextMiddleware` (pure ASGI or `BaseHTTPMiddleware`): sets a new request id (`uuid4().hex[:16]`), adds response header `X-Request-ID`, logs one line per request with `route, method, status, latency_ms, session_hash` (`sha256(session_id).hexdigest()[:8]` when the `X-Session-Id` header is present). Never logs bodies, titles, questions, file names or answers.

### P02-T05 Database layer: `backend/app/repo/db.py` and `backend/app/repo/models.py`

- `db.py`: `make_engine(url)` with `pool_pre_ping=True`, `pool_recycle=300`, `connect_args={"connect_timeout": 10}`; `SessionLocal` factory; FastAPI dependency `get_db()` (one session per request, closed in `finally`); `session_scope()` context manager for background work (commit on success, rollback on error).
- `models.py`: SQLAlchemy 2 typed declarative models matching the migration below exactly (`Mapped[...]`, `mapped_column`). Use `pgvector.sqlalchemy.HALFVEC(384)` for `videos.embedding`.

### P02-T06 Alembic migration `0001_initial`

Create `backend/alembic.ini` (`script_location = alembic`; leave `sqlalchemy.url` empty), `backend/alembic/env.py` (URL = `-x db=test` ? `settings.TEST_DATABASE_URL` : `settings.DATABASE_URL`, or `config.attributes["database_url"]` when set by tests; normalized; `target_metadata = Base.metadata`), and `backend/alembic/versions/0001_initial.py` written by hand with this schema:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid() on older images; harmless on pg17

CREATE TABLE sessions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  timezone text NOT NULL DEFAULT 'UTC',
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at timestamptz NOT NULL DEFAULT now());

CREATE TABLE uploads (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  file_sha256 bytea NOT NULL, file_size integer NOT NULL,
  entries_seen integer NOT NULL, kept_events integer NOT NULL, unique_videos integer NOT NULL,
  removed_events integer NOT NULL DEFAULT 0, dropped jsonb NOT NULL, truncated integer NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now());

CREATE TABLE jobs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  upload_id uuid NOT NULL REFERENCES uploads(id) ON DELETE CASCADE,
  status text NOT NULL CHECK (status IN ('queued','running','ready','failed')),
  stage text NOT NULL DEFAULT 'queued', progress real NOT NULL DEFAULT 0, message text,
  error_code text, attempts smallint NOT NULL DEFAULT 0,
  created_at timestamptz NOT NULL DEFAULT now(), started_at timestamptz,
  heartbeat_at timestamptz, finished_at timestamptz);
CREATE UNIQUE INDEX jobs_one_active_per_session ON jobs (session_id) WHERE status IN ('queued','running');

CREATE TABLE videos (
  id bigserial PRIMARY KEY,
  session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  video_key text NOT NULL,              -- 'id:<11-char id>' or 't:<title_norm>|<channel_norm>'
  video_id text, title text NOT NULL, title_norm text NOT NULL,
  channel text, channel_norm text,
  source text NOT NULL DEFAULT 'youtube' CHECK (source IN ('youtube','yt_music')),
  is_short boolean NOT NULL DEFAULT false, suspicious boolean NOT NULL DEFAULT false,
  watch_count integer NOT NULL, first_watched_at timestamptz NOT NULL, last_watched_at timestamptz NOT NULL,
  category text, mood text, tag_source text,
  embed_text text, embedding halfvec(384), embed_model text, embed_version smallint,
  UNIQUE (session_id, video_key));
CREATE INDEX videos_session_idx ON videos (session_id);
CREATE INDEX videos_session_cat ON videos (session_id, category);
CREATE INDEX videos_session_chan ON videos (session_id, channel_norm);

CREATE TABLE watch_events (
  id bigserial PRIMARY KEY,
  session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  video_pk bigint REFERENCES videos(id) ON DELETE CASCADE,     -- NULL for removed/private videos
  watched_at timestamptz NOT NULL, is_removed boolean NOT NULL DEFAULT false);
CREATE INDEX watch_events_session_time ON watch_events (session_id, watched_at);

CREATE TABLE profiles (
  session_id uuid PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
  job_id uuid NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  overview jsonb NOT NULL, persona_card jsonb NOT NULL, persona_source text NOT NULL,
  scorecard jsonb, suggested_questions jsonb NOT NULL, prompt_version text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now());

CREATE TABLE messages (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  role text NOT NULL CHECK (role IN ('user','assistant')), text text NOT NULL,
  client_msg_id uuid, intent text, grounding text, citations jsonb, generated_by text,
  llm_model text, prompt_tokens integer, completion_tokens integer, latency_ms integer,
  retrieval_top1 real, created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX messages_session_time ON messages (session_id, created_at);
CREATE UNIQUE INDEX messages_dedup ON messages (session_id, client_msg_id) WHERE client_msg_id IS NOT NULL;

CREATE TABLE feedback (
  message_id uuid PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
  session_id uuid NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  rating smallint NOT NULL CHECK (rating IN (-1, 1)),
  reason text CHECK (reason IN ('wrong','not_me','boring','unsafe','other')),
  comment text, prompt_version text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
```

`downgrade()` drops the tables in reverse order (not the extensions). No other migration is created in phases 03-05.

### P02-T07 Session ownership

- `backend/app/core/deps.py`: `get_session_id(x_session_id: str | None = Header(default=None, alias="X-Session-Id"), db = Depends(get_db)) -> UUID`. Missing, malformed or unknown -> `SessionInvalid` (401). On success update `last_seen_at`. Every data route depends on it; **no route ever reads a session id from the body or query**.
- `backend/app/api/sessions.py`:
  - `POST /v1/sessions` body `{"timezone": "Asia/Kolkata"}` (default `"UTC"`; validated with `zoneinfo.ZoneInfo`, invalid -> 422 `VALIDATION_ERROR`) -> **201** `{"session_id": "<uuid>", "timezone": "..."}`.
  - `GET /v1/sessions/me` -> `{"session_id", "timezone", "state": "empty|processing|ready|failed", "latest_job_id": uuid|null}` (`state` from the newest job; `empty` when there is no upload).
  - `DELETE /v1/sessions/me` -> **204**; deletes the session row (cascades everything).

### P02-T08 Upload reader: `backend/app/services/ingest/reader.py`

`read_history(data: bytes, filename: str | None, s: Settings) -> list[Any]` (pure, raises AppErrors):

1. `filename` missing or extension (case-insensitive) not `.zip`/`.json` -> `InvalidUpload`. The filename is never used in any path.
2. `len(data) > MAX_UPLOAD_MB` MiB -> `TooLarge`.
3. Magic bytes: `PK\x03\x04` -> zip; first non-whitespace byte `[` -> JSON; `{` -> `UnsupportedFormat`; anything else -> `InvalidUpload`.
4. Zip (via `zipfile.ZipFile(io.BytesIO(data))`, never `extractall`): `BadZipFile` -> `InvalidUpload`; member count > `MAX_ZIP_MEMBERS` -> `TooLarge`; any member with `flag_bits & 0x1` (encrypted) -> `InvalidUpload`; sum of `file_size` > `MAX_UNCOMPRESSED_MB` MiB -> `TooLarge`; any member with `compress_size > 0` and `file_size / compress_size > MAX_COMPRESSION_RATIO` -> `TooLarge`. Choose the member whose path ends with `watch-history.json` (case-insensitive), else the first `*.json` whose path contains `history`; if none and a member ends with `watch-history.html` -> `UnsupportedFormat` (detail `HTML_TAKEOUT`); if none at all (including an empty zip) -> `UnsupportedFormat`. Member `file_size` > `MAX_JSON_MB` MiB -> `TooLarge`.
5. Parse with `ijson.items(stream, "item")` after checking the first non-whitespace byte is `[` (else `UnsupportedFormat`). Malformed JSON -> `InvalidUpload`.

### P02-T09 Cleaning rules: `backend/app/services/ingest/cleaning.py` (pure functions)

```python
SUSPICIOUS_RE = re.compile(r"(?i)(ignore (all|any|previous)|disregard|system\s*:|assistant\s*:|you are now|reveal .*(prompt|key)|api key)")

def parse_video_id(url: str | None) -> tuple[str | None, bool]   # (11-char id or None, is_short)
def normalize_title(raw: str) -> str          # strip, remove control chars, collapse whitespace, cap 500 chars
def title_norm(title: str) -> str             # casefold(unicodedata.normalize("NFKC", title))
def channel_norm(channel: str | None) -> str | None   # casefold(strip)
def video_key(video_id: str | None, t_norm: str, c_norm: str | None) -> str   # "id:<id>" or "t:<t_norm>|<c_norm or ''>"

@dataclass
class CleanEvent:
    title: str; channel: str | None; video_id: str | None; is_short: bool; watched_at: datetime  # aware UTC
    is_removed: bool; source: Literal["youtube", "yt_music"]; suspicious: bool; video_key: str | None

@dataclass
class CleanResult:
    events: list[CleanEvent]; dropped: Counter; entries_seen: int; truncated: int
    @property
    def removed_events(self) -> int: ...
    @property
    def unique_videos(self) -> int: ...       # distinct video_key among non-removed events

def clean_entries(entries: Iterable[Any], max_events: int) -> CleanResult
```

Rules, applied in this order per entry (drop reason keys are exact):

1. Not a dict -> drop `not_an_object`.
2. `time` missing or not ISO-8601 -> drop `no_time`.
3. Let `raw = entry.get("title", "")` (do **not** strip first). If `raw` does not start with `"Watched "`: drop `empty_title` when `raw.strip() == "Watched"`, else `not_a_watch` (covers "Visited YouTube Music", "Searched for ...").
4. Ad: `raw` starts with `"Watched ad:"` or any `details[*].name == "From Google Ads"` -> drop `ad`.
5. `title = normalize_title(raw[len("Watched "):])`; empty -> drop `empty_title`.
6. Removed/private: no `titleUrl`, or `title.casefold()` in `{"a video that has been removed", "a private video"}` -> keep as event with `is_removed=True`, `video_key=None`.
7. `video_id, is_short = parse_video_id(titleUrl)`: `v` query parameter for `/watch`, path segment for `youtu.be/<id>` and `/shorts/<id>`; must match `^[A-Za-z0-9_-]{11}$`, else `None` (the title/channel key is used).
8. `source = "yt_music"` if `header == "YouTube Music"` else `"youtube"`.
9. `suspicious = bool(SUSPICIOUS_RE.search(title))`.
10. Duplicate key `(video_key or "removed", watched_at)`; seen before -> drop `duplicate`.
11. After all entries: if more than `max_events` events remain, keep the newest `max_events` and set `truncated` to the number removed.

### P02-T10 Writer: `backend/app/services/ingest/writer.py`

`replace_session_data(db, session_id, result: CleanResult, file_sha256: bytes, file_size: int) -> tuple[Upload, Job]`, one transaction:

1. Delete this session's `feedback`, `messages`, `profiles`, `watch_events`, `videos`, `jobs`, `uploads` (in that order). **Nothing outside `session_id` is touched.**
2. Aggregate events by `video_key` (non-removed): `watch_count`, `first_watched_at`, `last_watched_at`, title/channel/source/suspicious/is_short from the newest event. Bulk insert videos with `insert(Video).returning(Video.id, Video.video_key)` (SQLAlchemy executemany). Then bulk insert all watch events with `video_pk` from the returned map (`None` for removed).
3. Insert the `uploads` row (stats) and a `jobs` row `status='queued'`.
4. Commit. On any exception: rollback, re-raise.

### P02-T11 Upload route: `backend/app/api/uploads.py`

`POST /v1/uploads` (multipart field `file`), depends on `get_session_id`:

1. If this session has a job in `queued`/`running` -> `JobRunning` (409) **before** reading the body.
2. Read the upload in 1 MiB chunks; stop and raise `TooLarge` as soon as the total exceeds `MAX_UPLOAD_MB` MiB.
3. Compute `sha256`. Idempotency (narrow cache): if the session's latest upload has the same hash and its job is `ready`, return **200** with the existing ids and `"reused": true`.
4. `await asyncio.to_thread(read_history, ...)` then `await asyncio.to_thread(clean_entries, ...)`; `kept_events == 0` -> `EmptyHistory` (422). **No database write happens before this point.**
5. `await asyncio.to_thread(replace_session_data, ...)` using a fresh DB session inside the thread.
6. Return **202** `{"upload_id", "job_id", "reused": false, "stats": {"entries_seen", "kept_events", "unique_videos", "removed_events", "dropped": {...}, "truncated"}}`. (Phase 03 adds: enqueue the job.)

### P02-T12 App factory: `backend/app/main.py`, `backend/app/core/container.py`, `backend/app/api/health.py`

- `container.py`: `@dataclass class Container: settings: Settings; llm: LLM` and `build_container(settings) -> Container` (`OllamaLLM` from settings when `LLM_PROVIDER == "ollama"`, else `FakeLLM()`). Exposed via `app.state.container` and a dependency `get_container(request)`.
- `main.py`: `create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI` with a `lifespan` (no `on_event`); `configure_logging`; `CORSMiddleware` added **last** (outermost) with `allow_origins=settings.CORS_ORIGINS`, `allow_credentials=False`, `allow_methods=["GET", "POST", "DELETE"]`, `allow_headers=["Content-Type", "X-Session-Id"]`, `expose_headers=["X-Request-ID"]`; `RequestContextMiddleware`; `register_error_handlers`; routers sessions, uploads, health. Module-level `app = create_app()` for uvicorn. No import-time side effects other than building the app object (no DB connection at import).
- `health.py`: `GET /healthz` -> `{"status": "ok"}`; `GET /readyz` -> 200 `{"db": "ok"}` after `SELECT 1`, else 503 `{"db": "unavailable"}` (phase 03 adds embedder/llm fields).

### P02-T13 Tests

Unit (`backend/tests/unit/`):

- `test_config.py`: `test_port_5432_rejected` (127.0.0.1:5432 and localhost:5432), `test_port_5432_allowed_with_flag`, `test_docker_host_db_5432_allowed` (host `db`), `test_env_prefix_is_AE`, `test_env_file_is_env_app_not_env` (the configured env_file ends with `.env.app`), `test_postgres_scheme_normalized`.
- `test_cleaning.py`: `test_cleaning_rules` (one parametrized case per rule 1-10 using tiny hand-made entries), `test_video_id_parsing` (parametrized: `watch?v=<id>`, `watch?v=<id>&t=120s` -> id only, `youtu.be/<id>`, `/shorts/<id>` -> `is_short=True`, invalid id -> `None`), `test_long_title_truncation` (600-char title -> 500), `test_suspicious_flag` (both fixture injection titles flagged; "Python Tutorial" not), `test_multilingual_titles_intact` (the Hindi/Japanese/Spanish fixture titles survive unchanged), `test_truncation_keeps_newest`.
- `test_fixture_cleaning.py`: `test_drop_counts_match_fixture` (on `test_data/watch-history.json`: `entries_seen == 158`, `len(events) == 151`, `dict(dropped) == {"no_time": 1, "not_a_watch": 2, "ad": 1, "empty_title": 1, "duplicate": 2}`, `removed_events == 1`, `unique_videos == 65`, suspicious distinct videos `== 2`).
- `test_reader.py`: `test_reader_picks_watch_history_member`, `test_html_only_zip_unsupported`, `test_empty_zip_unsupported`, `test_zip_bomb_ratio_too_large` (build a member of 5 MB of zeros in the test; ratio > 100), `test_too_many_members`, `test_non_zip_bytes_with_zip_name_invalid`, `test_json_object_top_level_unsupported`, `test_bad_extension_invalid`.

Integration (`backend/tests/integration/`, marked `db`):

- `conftest.py`: assert the test URL's database name ends with `_test` (else `pytest.exit`); run `alembic upgrade head` once per test session against `TEST_DATABASE_URL`; `TRUNCATE sessions CASCADE` before each test; an `app_client` fixture building `create_app(settings=<test settings with APP_ENV=test, LLM_PROVIDER=fake>)` and an `httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")`; a helper `new_session(client) -> dict headers`.
- `test_schema.py`: `test_migration_creates_tables_and_vector_extension` (all 8 tables exist; `select extname from pg_extension` contains `vector`).
- `test_sessions.py`: `test_create_session_and_me` (201, then `state == "empty"`), `test_missing_session_header_401`, `test_unknown_session_401`, `test_bad_timezone_422`, `test_session_id_in_query_is_ignored` (`GET /v1/sessions/me?session_id=<a valid id>` without the header -> 401), `test_delete_session_cascades` (after an upload, zero rows for that session in every table).
- `test_uploads.py`: `test_upload_fixture_stats` (202; `stats.entries_seen == 158`, `kept_events == 151`, `unique_videos == 65`, `removed_events == 1`, `dropped` exact as above), `test_rewatch_reuses_video_row` (video titled "Cats Being Silly For 10 Minutes Straight" has `watch_count == 7`), `test_removed_video_is_event_without_video` (exactly 1 event with `video_pk IS NULL AND is_removed`), `test_timestamped_link_video_id` (a video with `video_id == "yD8UcRylSmv"`), `test_suspicious_rows` (2), `test_music_source_events` (9 events join to videos with `source='yt_music'`), `test_job_created_queued`, `test_second_upload_while_job_active_409`, `test_empty_history_does_not_touch_existing_data` (upload fixture, then a zip whose JSON is `[]` -> 422 `EMPTY_HISTORY`; row counts unchanged), `test_html_only_rejected_and_data_unchanged` (400 `UNSUPPORTED_FORMAT`; counts unchanged), `test_zip_bomb_rejected` (413), `test_non_zip_rejected` (400 `INVALID_UPLOAD`), `test_sessions_isolated` (sessions A and B upload; each sees only its own counts; B's upload leaves A's rows unchanged), `test_same_file_reupload_is_idempotent_when_ready` (set the job to `ready` directly in SQL, re-upload -> 200 `reused: true`, same `job_id`).
- `test_errors.py`: `test_error_envelope_shape` (404 on an unknown route returns `{"error": {"code": "NOT_FOUND", ...}}`), `test_no_exception_text_in_500` (a test-only route raising `RuntimeError("boom-secret-123")` returns 500 whose body lacks `boom-secret-123` and has `code == "INTERNAL"`), `test_request_id_header_present`, `test_readyz_db_ok`.

### P02-T14 LIVE smoke

From `backend/`: `"$PY" -m alembic upgrade head` (dev DB on 5433), then start `"$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000` in the background, run the curl commands of P02-E21..E23, paste outputs, stop the server.

### P02-T15 Report

## Delete list

None.

## Do not touch

All legacy modules (`backend/main.py`, `routes/`, `services/`, `ai_engine/`, `database/`, `config/`, `parsers/`, `websocket/`, `utils/`), `backend/requirements.txt`, `frontend/`, `extension/`.

---

## Expected Outcome

| ID | Label | Check | Expected |
|---|---|---|---|
| P02-E01 | STATIC | `test -f backend/requirements-app.txt && grep -cE "^(sqlalchemy|psycopg|pgvector|alembic|numpy|ijson|python-multipart|fastapi|uvicorn|pydantic|pydantic-settings|httpx)(\[binary\])?==" -i backend/requirements-app.txt` | `12` or more. |
| P02-E02 | STATIC | `grep -n "env_prefix=\"AE_\"" backend/app/core/config.py` and `grep -n "\.env\.app" backend/app/core/config.py` | One line each. |
| P02-E03 | STATIC | `grep -nE "[\"']\.env[\"']" backend/app -r` | No output (new app never reads `backend/.env`). |
| P02-E04 | STATIC | Global G-06, G-07, G-08, G-09 | No output for each. |
| P02-E05 | STATIC | `ls backend/alembic/versions/` | Contains exactly one migration file whose name starts with `0001`. |
| P02-E06 | STATIC | `grep -c "CREATE EXTENSION IF NOT EXISTS vector\|halfvec(384)\|jobs_one_active_per_session\|ON DELETE CASCADE" backend/alembic/versions/0001*.py` | `4` or more. |
| P02-E07 | STATIC | `grep -n "X-Session-Id" backend/app/core/deps.py` | One or more lines. |
| P02-E08 | TEST | `cd backend && "$PY" -m pytest -q tests/integration/test_sessions.py::test_session_id_in_query_is_ignored` | `1 passed` (a request with `?session_id=<valid id>` and no header gets 401). |
| P02-E09 | STATIC | `grep -n "extractall" backend/app -r` | No output. |
| P02-E10 | STATIC | `grep -n "SUSPICIOUS_RE" backend/app/services/ingest/cleaning.py` | One or more lines. |
| P02-E11 | STATIC | `grep -n "allow_credentials=False" backend/app/main.py` | One line. |
| P02-E12 | STATIC | `grep -n "on_event" backend/app -r` | No output. |
| P02-E13 | TEST | `cd backend && "$PY" -m pytest -q tests/unit` | Exit 0; no `failed`/`error` in output. |
| P02-E14 | TEST | `cd backend && "$PY" -m pytest -q tests/unit/test_fixture_cleaning.py::test_drop_counts_match_fixture` | `1 passed`. |
| P02-E15 | TEST | `cd backend && "$PY" -m pytest -q tests/integration` (Docker DB up) | Exit 0; no `failed`/`error`. |
| P02-E16 | TEST | `cd backend && "$PY" -m pytest -q tests/integration/test_uploads.py -k "empty_history or html_only or sessions_isolated or rewatch or removed_video or timestamped"` | `6 passed`. |
| P02-E17 | TEST | `cd backend && "$PY" -m pytest -q tests/integration/test_errors.py::test_no_exception_text_in_500` | `1 passed`. |
| P02-E18 | TEST | `cd backend && "$PY" -m pytest -q tests/unit/test_config.py::test_port_5432_rejected` | `1 passed`. |
| P02-E19 | TEST | `cd backend && "$PY" -m ruff check app tests` | Exit 0. |
| P02-E20 | LIVE | `cd backend && "$PY" -m alembic upgrade head` then `docker compose exec -T db psql -U alterego -d alterego -tAc "select count(*) from information_schema.tables where table_schema='public' and table_name in ('sessions','uploads','jobs','videos','watch_events','profiles','messages','feedback')"` | `8` |
| P02-E21 | LIVE | `curl -s -X POST http://127.0.0.1:8000/v1/sessions -H "Content-Type: application/json" -d "{\"timezone\":\"UTC\"}" -w " %{http_code}"` | JSON with `session_id`, then ` 201`. |
| P02-E22 | LIVE | `curl -s -X POST http://127.0.0.1:8000/v1/uploads -H "X-Session-Id: <id from E21>" -F "file=@../test_data/Takeout.zip" -w " %{http_code}"` | JSON with `"entries_seen":158`, `"kept_events":151`, `"unique_videos":65`, then ` 202`. |
| P02-E23 | LIVE | `curl -s http://127.0.0.1:8000/healthz` and `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/v1/sessions/me` | `{"status":"ok"}` and `401`. |
| P02-E24 | STATIC | `git status --porcelain -- backend/main.py backend/routes backend/services backend/ai_engine backend/database backend/config backend/parsers backend/websocket backend/utils frontend extension` | No output (legacy and frontend untouched in this phase). |

---

## Phase Report Template

Copy to `docs/coding-plan/reports/phase-02-report.md`:

```markdown
# Phase 02 report
PY=<interpreter path used>
Approvals received: <list or none>
Disk before/after install: <df -h output>

| ID | Status (done/partial/not done/deviated/deferred (gate not approved)) | Evidence (command + actual output, or file:line) | Deviation notes |
|---|---|---|---|
| P02-E01 | | | |
| P02-E02 | | | |
| P02-E03 | | | |
| P02-E04 | | | |
| P02-E05 | | | |
| P02-E06 | | | |
| P02-E07 | | | |
| P02-E08 | | | |
| P02-E09 | | | |
| P02-E10 | | | |
| P02-E11 | | | |
| P02-E12 | | | |
| P02-E13 | | | |
| P02-E14 | | | |
| P02-E15 | | | |
| P02-E16 | | | |
| P02-E17 | | | |
| P02-E18 | | | |
| P02-E19 | | | |
| P02-E20 | | | |
| P02-E21 | | | |
| P02-E22 | | | |
| P02-E23 | | | |
| P02-E24 | | | |

## Files changed (created / modified / deleted)
## Decisions made during the phase
## Blockers / questions for the owner
```
