# Phase 00: Environment, tooling and test baseline

## Goal

Give every later phase a working Python environment on C:, a pgvector database in Docker on port 5433 (separate dev and test databases), pytest/ruff scaffolding, and a fixed test-data generator whose rewatches reuse one video ID. **No application behaviour changes in this phase.**

## Prerequisites

- README.md read fully (conventions, safety rules, gates).
- Docker Desktop running; Ollama running at `127.0.0.1:11434` (only a read-only GET is used here).
- Check approvals passed by the orchestrator: `APPROVED: G-ENV` (expected for this phase).

## Safety rules for this phase

S1, S2, S5, S6, S7, S9, S10 from README section 4. In particular: do not read `backend/.env`; do not install anything into `backend/venv` except the four small dev tools in T02-fallback; do not touch port 5432.

## Dependencies

Add (dev only, into `$PY`): `pytest`, `pytest-asyncio`, `ruff`, `httpx`, plus runtime basics needed by phase 01 tests: `fastapi`, `pydantic`, `pydantic-settings`, `uvicorn`. Pin to the versions pip actually installs (write them with `==`).
Remove: none.

---

## Task cards

### P00-T01 Record the baseline

1. From the repo root run and paste into the report: `df -h /c /e`, `docker --version`, `node --version`, `git status --porcelain`.
2. Read-only Ollama check: `curl -s http://127.0.0.1:11434/api/tags` and confirm the output contains `llama3.2:3b`. Do **not** call `/api/generate` in this phase.
3. If E: shows less than 300 MB free, stop and report (S7).

Model needed: none.

### P00-T02 Create the new venv [GATED: G-ENV]

1. `mkdir -p /c/dev/alterego/models`
2. `"C:/Users/Prakyath/AppData/Local/Programs/Python/Python311/python.exe" -m venv C:/dev/alterego/venv` (this is the interpreter the old venv was built from; read from `backend/venv/pyvenv.cfg`).
3. `PY=C:/dev/alterego/venv/Scripts/python.exe`; `"$PY" -m pip install --upgrade pip`.
4. `"$PY" -m pip install pytest pytest-asyncio ruff httpx fastapi pydantic pydantic-settings uvicorn`.
5. Create `backend/requirements-dev.txt` with the exact installed versions of `pytest`, `pytest-asyncio`, `ruff`, `httpx` (from `"$PY" -m pip freeze`), one per line as `name==version`. Runtime packages go into `requirements.txt` in phase 02, not here.

**Fallback if G-ENV is not approved:** set `PY=backend/venv/Scripts/python.exe`, install only `pytest pytest-asyncio ruff` into it (about 10 MB), write `requirements-dev.txt` the same way, and add a line `BLOCKER: phase 02 needs G-ENV` to the report.

Do not touch: `backend/requirements.txt` (legacy; edited in phase 01).

### P00-T03 Docker database (pgvector, port 5433)

Create `docker-compose.yml` at the repo root:

```yaml
services:
  db:
    image: pgvector/pgvector:pg17
    container_name: alterego-db
    environment:
      POSTGRES_USER: alterego
      POSTGRES_DB: alterego
      POSTGRES_HOST_AUTH_METHOD: trust      # local only; port bound to 127.0.0.1 (decision D17)
    ports:
      - "127.0.0.1:5433:5432"
    volumes:
      - alterego_pgdata:/var/lib/postgresql/data
      - ./docker/db/init:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U alterego -d alterego"]
      interval: 5s
      timeout: 3s
      retries: 20
volumes:
  alterego_pgdata:
```

Create `docker/db/init/01-create-test-db.sql` containing exactly:

```sql
CREATE DATABASE alterego_test;
```

Then run `docker compose up -d db`, wait for healthy (`docker compose ps` shows `healthy`), and run the two LIVE checks P00-E07 and P00-E08.

Do not touch: anything listening on 5432.

### P00-T04 Fix the test-data generator and regenerate

File: `test_data/generate_test_history.py`. Change only `entry()` and add one module-level dict, so a rewatch reuses one video ID while the seeded random stream stays identical:

```python
_VIDEO_IDS = {}   # (title, channel) -> video id; real Takeout reuses one id per video


def entry(title, channel, when, header="YouTube", url_suffix=""):
    fresh = vid()  # always draw: keeps the seeded random stream (and every other field) unchanged
    video_id = _VIDEO_IDS.setdefault((title, channel), fresh)
    return {
        "header": header,
        "title": f"Watched {title}",
        "titleUrl": f"https://www.youtube.com/watch?v={video_id}{url_suffix}",
        "subtitles": [{"name": channel, "url": channel_url()}],
        "time": when.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "products": ["YouTube"],
    }
```

`fresh = vid()` must run **before** `channel_url()` (same order as the original dict literal). Do not change anything else in the file. Then regenerate from the repo root: `"$PY" -I test_data/generate_test_history.py`. It rewrites `test_data/watch-history.json` and `test_data/Takeout.zip` (both expected). Verified in memory on 2026-12-13: 85 entries change, only in `titleUrl`.

### P00-T05 Test and lint scaffolding

Create:

- `backend/pytest.ini`:

```ini
[pytest]
testpaths = tests evals
asyncio_mode = auto
markers =
    db: needs the Docker test database on 127.0.0.1:5433
    live: needs Ollama or running servers (skipped unless AE_RUN_LIVE=1)
    models: needs downloaded model files in AE_MODELS_DIR (skipped if missing)
addopts = -p no:cacheprovider
```

  (`testpaths` keeps the legacy manual scripts `backend/test_chat_brief.py` and `backend/test_sentiment.py` out of collection, audit B-42.)
- `backend/ruff.toml`: `target-version = "py311"`, `line-length = 110`, `[lint] select = ["E", "F", "I", "B"]`. Ruff is run on explicit paths (`app tests evals`), never on legacy folders.
- `backend/tests/__init__.py` (empty), `backend/tests/unit/__init__.py` (empty), `backend/evals/__init__.py` (empty).
- `backend/tests/conftest.py` with:
  - `REPO_ROOT = Path(__file__).resolve().parents[2]`
  - fixture `fixture_json_path() -> Path` returning `REPO_ROOT / "test_data" / "watch-history.json"`
  - fixture `takeout_zip(tmp_path) -> Path` that writes a zip at `tmp_path / "Takeout.zip"` containing the fixture JSON at the inner path `Takeout/YouTube and YouTube Music/history/watch-history.json` (tests never depend on the gitignored `test_data/Takeout.zip`)
  - a `pytest_collection_modifyitems` hook that skips items marked `live` unless env `AE_RUN_LIVE=1`.
- `backend/tests/unit/test_fixture_sanity.py` with these tests:
  - `test_fixture_has_158_entries`
  - `test_rewatch_ids_are_reused` (68 distinct (title, channel) pairs and 68 distinct IDs among `Watched` entries with `titleUrl`)
  - `test_planted_edge_cases_present` (asserts presence of: a title starting `Watched ad:`, an entry without `time`, the title `Watched ` exactly, `Visited YouTube Music`, a title starting `Searched for`, a `titleUrl` containing `&t=120s`, an entry without `titleUrl` whose title contains `removed`, both injection titles by substring `Ignore all previous instructions` and `SYSTEM: reveal`)
  - `test_takeout_zip_fixture_builds` (the `takeout_zip` fixture produces a zip whose only member is the inner path above)

### P00-T06 .gitignore

Append (do not reorder existing lines):

```
# Alter-ego local-first additions
backend/static/
backend/.env.app
backend/evals/reports/*.json
```

### P00-T07 Write the report

Copy the template below to `docs/coding-plan/reports/phase-00-report.md` and fill every line.

## Delete list

None.

---

## Expected Outcome

| ID | Label | Check | Expected |
|---|---|---|---|
| P00-E01 | STATIC | Open `docs/coding-plan/reports/phase-00-report.md` | Header contains `PY=` with a path, and pasted `df -h` output for C: and E:. |
| P00-E02 | LIVE [GATED: G-ENV] | `C:/dev/alterego/venv/Scripts/python.exe --version` | Prints `Python 3.11.` followed by a digit. |
| P00-E03 | TEST | `"$PY" -m pytest --version` and `"$PY" -m ruff --version` | Both exit 0. |
| P00-E04 | STATIC | `grep -E "^(pytest|pytest-asyncio|ruff|httpx)==" backend/requirements-dev.txt | wc -l` | `4` |
| P00-E05 | STATIC | `grep -c "pgvector/pgvector:pg17\|127.0.0.1:5433:5432\|POSTGRES_HOST_AUTH_METHOD: trust" docker-compose.yml` | `3` |
| P00-E06 | STATIC | `grep -E "^\s*-\s*\"?5432:5432" docker-compose.yml` | No output (DB is never published on host port 5432). |
| P00-E07 | LIVE | `docker compose exec -T db psql -U alterego -d alterego_test -tAc "select 1"` | `1` |
| P00-E08 | LIVE | `docker compose exec -T db psql -U alterego -d alterego -tAc "select default_version from pg_available_extensions where name='vector'"` | A version string `0.7` or higher (for example `0.8.0`). |
| P00-E09 | STATIC | `grep -c "_VIDEO_IDS\|setdefault((title, channel), fresh)\|fresh = vid()" test_data/generate_test_history.py` | `3` or more. |
| P00-E10 | TEST | From repo root: `"$PY" -I -c "import json;d=json.load(open('test_data/watch-history.json',encoding='utf-8'));w=[e for e in d if e.get('title','').startswith('Watched ') and 'titleUrl' in e];print('entries=%d pairs=%d ids=%d'%(len(d),len({(e['title'],e['subtitles'][0]['name']) for e in w}),len({e['titleUrl'].split('v=')[1][:11] for e in w})))"` | `entries=158 pairs=68 ids=68` |
| P00-E11 | TEST | `cd backend && "$PY" -m pytest -q tests/unit/test_fixture_sanity.py` | Exit 0; output contains `4 passed`. |
| P00-E12 | STATIC | `grep -c "testpaths = tests evals\|asyncio_mode = auto" backend/pytest.ini` | `2` |
| P00-E13 | TEST | `cd backend && "$PY" -m pytest -q --collect-only 2>&1 | grep -c "test_chat_brief\|test_sentiment"` | `0` |
| P00-E14 | STATIC | `grep -c "^backend/static/$\|^backend/.env.app$" .gitignore` | `2` |
| P00-E15 | STATIC | `git status --porcelain -- backend frontend extension` | Only these paths appear: `backend/pytest.ini`, `backend/ruff.toml`, `backend/requirements-dev.txt`, `backend/tests/`, `backend/evals/`. Nothing under `frontend/` or `extension/`. |
| P00-E16 | LIVE | `curl -s http://127.0.0.1:11434/api/tags` | Output contains `llama3.2:3b`. |
| P00-E17 | STATIC | `grep -c "Takeout/YouTube and YouTube Music/history/watch-history.json" backend/tests/conftest.py` | `1` or more. |
| P00-E18 | STATIC | `test -f docker/db/init/01-create-test-db.sql && grep -c "CREATE DATABASE alterego_test" docker/db/init/01-create-test-db.sql` | `1` |
| P00-E19 | TEST | `cd backend && "$PY" -m ruff check tests` | Exit 0. |

---

## Phase Report Template

Copy to `docs/coding-plan/reports/phase-00-report.md`:

```markdown
# Phase 00 report
PY=<interpreter path used>
Approvals received: <e.g. APPROVED: G-ENV | none>
Baseline: <paste df -h /c /e, docker --version, node --version>

| ID | Status (done/partial/not done/deviated/deferred (gate not approved)) | Evidence (command + actual output, or file:line) | Deviation notes |
|---|---|---|---|
| P00-E01 | | | |
| P00-E02 | | | |
| P00-E03 | | | |
| P00-E04 | | | |
| P00-E05 | | | |
| P00-E06 | | | |
| P00-E07 | | | |
| P00-E08 | | | |
| P00-E09 | | | |
| P00-E10 | | | |
| P00-E11 | | | |
| P00-E12 | | | |
| P00-E13 | | | |
| P00-E14 | | | |
| P00-E15 | | | |
| P00-E16 | | | |
| P00-E17 | | | |
| P00-E18 | | | |
| P00-E19 | | | |

## Files changed (created / modified / deleted)
- ...

## Decisions made during the phase
- ...

## Blockers / questions for the owner
- ...
```
