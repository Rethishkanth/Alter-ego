# Phase 00 report
PY=C:/dev/alterego/venv/Scripts/python.exe
Approvals received: APPROVED: G-ENV
Baseline:
```
$ df -h /c /e
Filesystem      Size  Used Avail Use% Mounted on
C:              455G  309G  147G  68% /c
E:               20G   20G  445M  98% /e
$ docker --version   -> Docker version 29.5.2, build 79eb04c
$ node --version     -> v24.13.0
$ git status --porcelain (at start)
?? docs/architecture-review.md  ?? docs/audit-report.md  ?? docs/coding-plan/  ?? docs/opus-review-prompt.md  ?? test_data/
$ curl -s http://127.0.0.1:11434/api/tags  -> contains llama3.2:3b
```
E: has 445 MB free (>= 300 MB, S7 ok).

| ID | Status | Evidence | Deviation notes |
|---|---|---|---|
| P00-E01 | done | This header: `PY=` path and `df -h` output for C: and E: above. | |
| P00-E02 | done | `C:/dev/alterego/venv/Scripts/python.exe --version` -> `Python 3.11.9` | |
| P00-E03 | done | `"$PY" -m pytest --version` -> `pytest 9.2.0` (exit 0); `"$PY" -m ruff --version` -> `ruff 0.17.7` (exit 0) | |
| P00-E04 | done | `grep -E "^(pytest\|pytest-asyncio\|ruff\|httpx)==" backend/requirements-dev.txt \| wc -l` -> `4` (pytest==9.2.0, pytest-asyncio==1.5.0, ruff==0.17.7, httpx==0.29.0) | |
| P00-E05 | done | `grep -c ... docker-compose.yml` -> `3` | |
| P00-E06 | done | `grep -E "^\s*-\s*\"?5432:5432" docker-compose.yml` -> no output | |
| P00-E07 | not done | `docker compose up -d db` -> `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine ... The system cannot find the file specified.` Docker daemon is not running; container never started. | Blocker: Docker Desktop not running (phase prerequisite). I did not launch it myself. |
| P00-E08 | not done | Same reason as P00-E07. | Same blocker. |
| P00-E09 | done | `grep -c "_VIDEO_IDS\|setdefault((title, channel), fresh)\|fresh = vid()" test_data/generate_test_history.py` -> `3` | |
| P00-E10 | done | `entries=158 pairs=68 ids=68` (after regenerating: `Wrote 158 entries -> watch-history.json and Takeout.zip`) | |
| P00-E11 | done | `cd backend && "$PY" -m pytest -q tests/unit/test_fixture_sanity.py` -> `4 passed in 0.07s` (plus a pytest-asyncio loop-scope deprecation warning) | |
| P00-E12 | done | `grep -c "testpaths = tests evals\|asyncio_mode = auto" backend/pytest.ini` -> `2` | |
| P00-E13 | done | `pytest -q --collect-only \| grep -c "test_chat_brief\|test_sentiment"` -> `0` | |
| P00-E14 | done | `grep -c "^backend/static/$\|^backend/.env.app$" .gitignore` -> `2` | |
| P00-E15 | done | `git status --porcelain -- backend frontend extension` -> `?? backend/evals/`, `?? backend/pytest.ini`, `?? backend/requirements-dev.txt`, `?? backend/ruff.toml`, `?? backend/tests/`. Nothing under frontend/ or extension/. | |
| P00-E16 | done | `curl -s http://127.0.0.1:11434/api/tags \| grep -c 'llama3.2:3b'` -> `1` | |
| P00-E17 | done | `grep -c "Takeout/YouTube and YouTube Music/history/watch-history.json" backend/tests/conftest.py` -> `1` | |
| P00-E18 | done | `test -f docker/db/init/01-create-test-db.sql && grep -c "CREATE DATABASE alterego_test" ...` -> `1` | |
| P00-E19 | done | `cd backend && "$PY" -m ruff check tests` -> `All checks passed!` exit 0 (first run flagged E501 in the test file; I wrapped the line, no test content changed) | |

Global greps (README section 6, "From" 00 or lower): none apply.

## Files changed (created / modified / deleted)
- Created: `docker-compose.yml`, `docker/db/init/01-create-test-db.sql`, `backend/requirements-dev.txt`, `backend/pytest.ini`, `backend/ruff.toml`, `backend/tests/__init__.py`, `backend/tests/conftest.py`, `backend/tests/unit/__init__.py`, `backend/tests/unit/test_fixture_sanity.py`, `backend/evals/__init__.py`, this report.
- Modified: `.gitignore` (appended 3 lines + comment), `test_data/generate_test_history.py` (`entry()` and `_VIDEO_IDS`), regenerated `test_data/watch-history.json` and `test_data/Takeout.zip` (expected; test_data is untracked).
- Outside repo: `C:/dev/alterego/venv` (Python 3.11.9; pytest, pytest-asyncio, ruff, httpx, fastapi, pydantic, pydantic-settings, uvicorn), `C:/dev/alterego/models` (empty).
- Deleted: none.

## Decisions made during the phase
- `requirements-dev.txt` holds only the four pinned dev tools, as the card says (runtime pins go in phase 02).
- Wrapped one over-long line in `test_rewatch_ids_are_reused` to satisfy ruff line-length 110 (E19).
- `conftest.py` uses a module constant `TAKEOUT_INNER_PATH` for the inner zip path.

## Blockers / questions for the owner
- Docker Desktop is not running (docker daemon pipe missing), so `docker compose up -d db` was not run and P00-E07 / P00-E08 are not done. Start Docker Desktop, then run `docker compose up -d db`, wait for `healthy`, and run those two checks (or re-run this step). All files they need (`docker-compose.yml`, init SQL) are in place.
