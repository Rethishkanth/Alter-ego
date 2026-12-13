# Phase 05 timezone fix

Bug: `Asia/Calcutta` passes zoneinfo, was stored raw, then Postgres rejected it in `AT TIME ZONE` (analysis job INTERNAL).

## Files changed
- new `backend/app/core/timezones.py`: `is_valid_zoneinfo`, `resolve_pg_timezone` (pure), `pg_timezone_names(db)` (cached per process from `pg_timezone_names`), `resolve_timezone(db, name)`; `ALIASES` table (Calcutta, Saigon, Katmandu, Rangoon, Kiev, Buenos_Aires, plus a few others); unresolved -> `UTC`.
- `backend/app/api/sessions.py`: validator still rejects zoneinfo-invalid names (422 VALIDATION_ERROR, unchanged); `create_session` stores the resolved name.
- `backend/app/services/analysis/overview.py`: `get_overview` and `stats_buckets` resolve tz at point of use (covers existing rows).
- `backend/app/services/chat/orchestrator.py`: `_load_context` resolves tz (chat SQL tools use the same `AT TIME ZONE`).

## Tests added (no existing expectation changed)
- `tests/unit/test_timezones.py` (resolver, aliases, fallback, zoneinfo validation)
- `tests/integration/test_sessions.py::test_legacy_timezone_name_is_resolved_on_create`
- `tests/integration/test_pipeline.py::test_pipeline_ready_with_legacy_timezone` (create with Asia/Calcutta, upload fixture Takeout, job ready, 151 events / 65 videos)
- `tests/integration/test_pipeline.py::test_overview_tolerates_stored_legacy_timezone` (row rewritten to Asia/Calcutta, job runs, profile and /v1/stats OK)

## Outputs
- `pytest -q`: 298 passed
- `ruff check app tests evals scripts`: All checks passed
- README section 6 greps (G-01..G-11, ungated): all empty
- Live server smoke check not run; the integration tests exercise the same path through the ASGI client.
