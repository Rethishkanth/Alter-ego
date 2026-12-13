# Phase 00 check
Checked: 2026-12-13 15:27; PY=C:/dev/alterego/venv/Scripts/python.exe; Docker DB: down (Docker daemon not running; `docker compose up -d db` not attempted, Docker Desktop not started)
Approvals in report: APPROVED: G-ENV
Summary: PASS 17, PASS-EVIDENCE 0, FAIL 0, UNVERIFIABLE 2, UNVERIFIED-LIVE 0, N/A-GATED 0
Verdict: PHASE PASSED (zero FAIL)

## Expected Outcome
| ID | Label | Grade | What I ran or read | Actual result (short) | Report claimed | Note |
|---|---|---|---|---|---|---|
| P00-E01 | STATIC | PASS | Read report header; `df -h /c /e` | Header has `PY=` path and df output for C: (147G free) and E: (445M free) | done | |
| P00-E02 | LIVE [GATED: G-ENV] | PASS | Re-ran `C:/dev/alterego/venv/Scripts/python.exe --version` | `Python 3.11.9` | done | Gate approved, graded normally. |
| P00-E03 | TEST | PASS | `"$PY" -m pytest --version`; `"$PY" -m ruff --version` | `pytest 9.2.0` rc 0; `ruff 0.17.7` rc 0 | done | |
| P00-E04 | STATIC | PASS | `grep -E "^(pytest\|pytest-asyncio\|ruff\|httpx)==" backend/requirements-dev.txt \| wc -l` | `4` | done | |
| P00-E05 | STATIC | PASS | `grep -c "pgvector/pgvector:pg17\|127.0.0.1:5433:5432\|POSTGRES_HOST_AUTH_METHOD: trust" docker-compose.yml` | `3` | done | |
| P00-E06 | STATIC | PASS | `grep -E "^\s*-\s*\"?5432:5432" docker-compose.yml` | No output (rc 1) | done | |
| P00-E07 | LIVE (run as TEST-type DB check) | UNVERIFIABLE | Not run: Docker daemon is not running (`docker compose ps` returns npipe error). Did not start Docker Desktop. | Container not started | not done | Docker not available per checker rules; not a FAIL. Plan labels it LIVE, but it needs the DB container. |
| P00-E08 | LIVE (run as TEST-type DB check) | UNVERIFIABLE | Not run: same Docker blocker. | Container not started | not done | Same as E07. |
| P00-E09 | STATIC | PASS | `grep -c "_VIDEO_IDS\|setdefault((title, channel), fresh)\|fresh = vid()" test_data/generate_test_history.py` | `3`; `entry()` at lines 116-128 has `fresh = vid()` before `channel_url()` | done | |
| P00-E10 | TEST | PASS | Ran the plan's `"$PY" -I -c` one-liner | `entries=158 pairs=68 ids=68` | done | |
| P00-E11 | TEST | PASS | `cd backend && "$PY" -m pytest -q tests/unit/test_fixture_sanity.py` | `4 passed in 0.06s`, rc 0 (deprecation warning only) | done | |
| P00-E12 | STATIC | PASS | `grep -c "testpaths = tests evals\|asyncio_mode = auto" backend/pytest.ini` | `2` | done | |
| P00-E13 | TEST | PASS | `cd backend && "$PY" -m pytest -q --collect-only 2>&1 \| grep -c "test_chat_brief\|test_sentiment"` | `0` | done | |
| P00-E14 | STATIC | PASS | `grep -c "^backend/static/$\|^backend/.env.app$" .gitignore` | `2` | done | |
| P00-E15 | STATIC | PASS | `git status --porcelain -- backend frontend extension` | Only `backend/evals/`, `backend/pytest.ini`, `backend/requirements-dev.txt`, `backend/ruff.toml`, `backend/tests/` | done | |
| P00-E16 | LIVE | PASS | Re-ran read-only GET `curl -s http://127.0.0.1:11434/api/tags \| grep -c 'llama3.2:3b'` | `1` | done | Server answered; re-run by checker. |
| P00-E17 | STATIC | PASS | `grep -c "Takeout/YouTube and YouTube Music/history/watch-history.json" backend/tests/conftest.py` | `1` | done | |
| P00-E18 | STATIC | PASS | `test -f docker/db/init/01-create-test-db.sql && grep -c "CREATE DATABASE alterego_test" ...` | `1` | done | |
| P00-E19 | TEST | PASS | `cd backend && "$PY" -m ruff check tests` | `All checks passed!` rc 0 | done | |

## Global greps
| G-id | Grade | Output (first lines if any) |
|---|---|---|
| (none) | N/A | No G-xx in README section 6 has a "From" of 00 or lower (G-01 onward are From 01 or later), so none were run. The report also says none apply. |

## Scope
- Deletions outside the Delete lists: none. `git status` shows no deleted paths; `git diff --stat` shows only `.gitignore` (+5 lines, the 3 required lines plus a comment and blank line).
- Do-not-touch warnings: none. `backend/requirements.txt` is not in the diff. The report's "Files changed" list covers every path in `git status` for this phase. `test_data/` is untracked, so I could not diff `generate_test_history.py` against git. I checked the `entry()` function by eye only.
- Report completeness: ok. All 19 rows (E01-E19) are present. `PY=` and `Approvals received:` lines exist.

## FAIL details for the implementer
- None.

## For the owner
- UNVERIFIED-LIVE items and what evidence would settle them: none.
- UNVERIFIABLE items and why:
  - P00-E07 and P00-E08: Docker Desktop is not running, so the `alterego-db` container was never started. To settle them, start Docker Desktop, run `docker compose up -d db` from the repo root, wait for `healthy` in `docker compose ps`, then run `docker compose exec -T db psql -U alterego -d alterego_test -tAc "select 1"` (expect `1`) and the `pg_available_extensions` query for `vector` (expect `0.7` or higher). The plan labels these LIVE, but they need the DB container, so the checker treats them as UNVERIFIABLE.
  - Because the DB checks are open, phase 00 is only partly confirmed. The zero-FAIL rule is met.
