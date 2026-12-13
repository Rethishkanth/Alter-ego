# Phase 02 report
PY=C:/dev/alterego/venv/Scripts/python.exe
Approvals received: APPROVED: G-ENV
Disk before/after install (`df -h /c /e`):
```
before: C: 455G 311G 145G 69% /c    E: 20G 20G 444M 98% /e
after:  C: 455G 311G 145G 69% /c    E: 20G 20G 444M 98% /e   (443M at the end of the phase)
```
Install: `"$PY" -m pip install sqlalchemy "psycopg[binary]" pgvector alembic numpy ijson python-multipart` installed alembic 1.20.1, ijson 3.6.0, numpy 2.4.6, pgvector 0.5.1, psycopg 3.3.10, python-multipart 0.0.34, SQLAlchemy 2.1.10 (plus tzdata, Mako, MarkupSafe). Nothing was written to E: except source files.

| ID | Status | Evidence | Deviation notes |
|---|---|---|---|
| P02-E01 | done | `grep -cE "^(sqlalchemy\|psycopg\|...)(\[binary\])?==" -i backend/requirements-app.txt` -> `12`; file at `backend/requirements-app.txt` | none |
| P02-E02 | done | `config.py:26: model_config = SettingsConfigDict(env_prefix="AE_", env_file=str(BACKEND_DIR / ".env.app"),` ; `.env.app` grep gives config.py:1 (docstring) and :26 | The `.env\.app` grep returns 2 lines (docstring + config line), the config line itself is one. |
| P02-E03 | done | `grep -nE "[\"']\.env[\"']" backend/app -r` -> no output | none |
| P02-E04 | done | G-06, G-07, G-08, G-09 run from repo root with `$X`: all four empty. (G-09 first matched two `detail=f"...{type(exc).__name__}"` lines in `reader.py`; rewritten to plain strings, re-run empty.) | none |
| P02-E05 | done | `ls backend/alembic/versions/` -> `0001_initial.py` | none |
| P02-E06 | done | `grep -c "CREATE EXTENSION IF NOT EXISTS vector\|halfvec(384)\|jobs_one_active_per_session\|ON DELETE CASCADE" backend/alembic/versions/0001*.py` -> `14` | none |
| P02-E07 | done | `backend/app/core/deps.py:16,17,19,23` contain `X-Session-Id` | none |
| P02-E08 | done | `pytest -q tests/integration/test_sessions.py::test_session_id_in_query_is_ignored` -> `1 passed in 0.17s` | none |
| P02-E09 | done | `grep -n "extractall" backend/app -r` -> no output | none |
| P02-E10 | done | `cleaning.py:13: SUSPICIOUS_RE = re.compile(` and `:158` use | none |
| P02-E11 | done | `backend/app/main.py:41: allow_credentials=False,` | none |
| P02-E12 | done | `grep -n "on_event" backend/app -r` -> no output | none |
| P02-E13 | done | `pytest -q tests/unit` -> `67 passed in 0.77s`, exit 0 | none |
| P02-E14 | done | `pytest -q tests/unit/test_fixture_cleaning.py::test_drop_counts_match_fixture` -> `1 passed in 0.03s` | none |
| P02-E15 | done | `pytest -q tests/integration` (Docker DB 5433) -> `25 passed in 3.45s` | none |
| P02-E16 | done | `pytest -q tests/integration/test_uploads.py -k "empty_history or html_only or sessions_isolated or rewatch or removed_video or timestamped"` -> `6 passed, 8 deselected` | none |
| P02-E17 | done | `pytest -q tests/integration/test_errors.py::test_no_exception_text_in_500` -> `1 passed in 0.12s` | none |
| P02-E18 | done | `pytest -q tests/unit/test_config.py::test_port_5432_rejected` -> `1 passed in 0.46s` | The test loops over three URLs and both URL fields inside one test (not parametrized) so the output is exactly `1 passed`. |
| P02-E19 | done | `cd backend && "$PY" -m ruff check app tests` -> `All checks passed!` exit 0 | none |
| P02-E20 | done | `"$PY" -m alembic upgrade head` (dev DB 5433, ok) then `docker compose exec -T db psql -U alterego -d alterego -tAc "select count(*) ..."` -> `8` | none |
| P02-E21 | done | `curl -s -X POST http://127.0.0.1:8000/v1/sessions -H "Content-Type: application/json" -d "{\"timezone\":\"UTC\"}" -w " %{http_code}"` -> `{"session_id":"6bcbe52d-5d24-4336-b664-f50cefec1e39","timezone":"UTC"} 201` | none |
| P02-E22 | done | `curl -s -X POST http://127.0.0.1:8000/v1/uploads -H "X-Session-Id: 6bcbe52d-..." -F "file=@../test_data/Takeout.zip" -w " %{http_code}"` -> `{"upload_id":"995e1913-...","job_id":"284e75b3-...","reused":false,"stats":{"entries_seen":158,"kept_events":151,"unique_videos":65,"removed_events":1,"dropped":{"ad":1,"no_time":1,"duplicate":2,"empty_title":1,"not_a_watch":2},"truncated":0}} 202` | none |
| P02-E23 | done | `curl -s http://127.0.0.1:8000/healthz` -> `{"status":"ok"}`; `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8000/v1/sessions/me` -> `401`. Also `/readyz` -> `{"db":"ok"}`. The smoke session was deleted afterwards via `DELETE /v1/sessions/me` -> 204. uvicorn (PID 18756, started by me) was stopped; port 8000 is free. | none |
| P02-E24 | partial | `git status --porcelain -- backend/main.py backend/routes ... frontend extension` is NOT empty, but every listed entry (` M backend/main.py`, ` M backend/routes/*.py`, ` D backend/routes/proxy.py`, ` M backend/services/*.py`, ` M frontend/src/pages/ChatPage.jsx`, ...) is the uncommitted phase-01 work already present in the git status at the start of this run. I created or edited nothing in those paths in phase 02 (all new files are under `backend/app/`, `backend/alembic/`, `backend/tests/`, plus 3 root files in `backend/`). | The command can only be empty if phase 01 was committed. No file under the "Do not touch" list was modified by this phase. |

Global greps with "From" <= 02 (run from repo root with the `$X` exclusions): G-01, G-02, G-03, G-04, G-05, G-09, G-06, G-07, G-08 all printed no output.

Full backend suite at the end: `"$PY" -m pytest -q tests` -> `90 passed` (65 unit + 25 integration; the count is 90 after E18 became a single test).

## Files changed (created / modified / deleted)
Created:
- `backend/requirements-app.txt`, `backend/.env.app.example`, `backend/alembic.ini`
- `backend/alembic/env.py`, `backend/alembic/script.py.mako`, `backend/alembic/versions/0001_initial.py`
- `backend/app/core/config.py`, `error_handlers.py`, `logging.py`, `deps.py`, `container.py`
- `backend/app/repo/__init__.py`, `db.py`, `models.py`
- `backend/app/api/__init__.py`, `health.py`, `sessions.py`, `uploads.py`
- `backend/app/services/__init__.py`, `backend/app/services/ingest/__init__.py`, `reader.py`, `cleaning.py`, `writer.py`
- `backend/app/main.py`
- `backend/tests/unit/test_config.py`, `test_cleaning.py`, `test_fixture_cleaning.py`, `test_reader.py`
- `backend/tests/integration/__init__.py`, `conftest.py`, `test_schema.py`, `test_sessions.py`, `test_uploads.py`, `test_errors.py`
- this report

Modified: `backend/app/core/errors.py` (appended 9 classes; phase-01 classes unchanged).
Deleted: none.

## Decisions made during the phase
- `get_db()` reads the session factory from `request.app.state.session_factory`; the engine is built per app in `create_app` (no import-time connection; `APP_ENV=test` selects `TEST_DATABASE_URL`). `SessionLocal` exists in `db.py` as an unbound `sessionmaker` for the name in the card but the app uses `app.state`.
- `RequestContextMiddleware` is pure ASGI. It also converts an unhandled exception into the 500 `INTERNAL` envelope itself, so the 500 carries `X-Request-ID` and the same request id. A matching `Exception` handler is also registered.
- `Depends(...)` and `Header(...)` use `Annotated[...]` aliases to satisfy ruff B008 without changing `ruff.toml`.
- Upload route is `async` and takes `Request`; it checks the active job first, then rejects early on a `Content-Length` larger than the limit plus 1 MiB, then calls `await request.form()` and reads the file in 1 MiB chunks. The active-job check precedes any reading by my code, but Starlette still spools the multipart body to a temp file when parsing the form.
- A concurrent-upload race is handled by mapping the `jobs_one_active_per_session` IntegrityError to `JobRunning`.
- Migration is hand-written SQL via `op.execute` (as the card shows); named CHECK constraints are mirrored in `models.py`.
- Empty zip (`PK\x05\x06` magic) is treated as a zip so it yields `UnsupportedFormat` per the card, instead of `InvalidUpload` (the plan's single magic `PK\x03\x04` would have made an empty zip "invalid").
- Zip member read is capped at `MAX_JSON_MB` even if the header sizes lie.
- Extra tests beyond the card (kept in the named files): `test_reader_plain_json`, `test_upload_size_limit`, `test_malformed_json_invalid`, `test_cleaning_rule6_removed_video`, `test_cleaning_rule7_8_9_kept_event`, `test_cleaning_rule7_fallback_key_without_valid_id`, `test_cleaning_rule10_duplicate`. `test_cleaning_rules` is parametrized for rules 1-5; rules 6-10 have their own tests.
- Test-only route for `test_no_exception_text_in_500` is added to the app instance inside the test, not in app code.
- `MAX_VIDEOS_PER_SESSION` is a setting only; the card gives no enforcement rule, so it is not enforced in this phase.

## Blockers / questions for the owner
- P02-E24 cannot be empty until the phase-01 changes are committed; consider committing phase 01 so the checker can isolate this phase's diff.
- pytest prints a pytest-asyncio deprecation warning about `asyncio_default_fixture_loop_scope` (from the phase-00 `pytest.ini`, not touched here). Harmless.
- No other blockers.
