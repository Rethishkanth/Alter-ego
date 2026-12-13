# Phase 06 check
Checked: 2026-12-13 21:20 IST; PY=C:/dev/alterego/venv/Scripts/python.exe; Docker DB: up (container alterego-db, pgvector/pgvector:pg17, healthy, 127.0.0.1:5433)
Approvals in report: G-DEL-LEGACY=yes G-DEP-RM=yes G-DEL-EXTRA=yes
Summary: PASS 15, PASS-EVIDENCE 2, FAIL 0, UNVERIFIABLE 0, UNVERIFIED-LIVE 0, N/A-GATED 0
Verdict: PHASE PASSED (zero FAIL)

## Expected Outcome
| ID | Label | Grade | What I ran or read | Actual result (short) | Report claimed | Note |
|---|---|---|---|---|---|---|
| P06-E01 | STATIC | PASS | Ran the T01 step 2 grep over backend/app, tests, evals, scripts | No output | done (no output) | |
| P06-E02 | STATIC | PASS | Ran the T01 step 3 grep over frontend/src | No output | done (no output) | |
| P06-E03 | STATIC [G-DEL-LEGACY] | PASS | Ran the for-loop over all 16 listed paths; separately tested `backend/static` | No output; backend/static absent | done (backend/static removed) | |
| P06-E04 | STATIC [G-DEL-LEGACY] | PASS | Ran G-12, G-13, G-14 with `$X` | No output for each | done (no output) | |
| P06-E05 | STATIC [G-DEP-RM] | PASS | `grep -ciE` ... backend/requirements.txt | `0` | `0` | |
| P06-E06 | STATIC [G-DEP-RM] | PASS | `grep -ciE` ... backend/requirements.txt; `test ! -e backend/requirements-app.txt` | `6`; requirements-app absent | `6`; absent | |
| P06-E07 | STATIC [G-DEP-RM] | PASS | `grep -cE` ... frontend/package.json | `0` | `0` | |
| P06-E08 | STATIC [G-DEP-RM] | PASS | `grep -cE` ... frontend/package.json | `3` | `3` | |
| P06-E09 | TEST | PASS | `"$PY" -m pip check` (run in repo root) | `No broken requirements found.` | same | |
| P06-E10 | TEST | PASS | `cd backend && "$PY" -m pytest -q` (Docker DB up) | exit 0; `298 passed in 45.42s`; 0 failed/error lines | `298 passed in 43.98s` | Timing differs only; count matches. Test DB default is 127.0.0.1:5433 (verified in app/core/config.py); 5432 is refused. |
| P06-E11 | TEST | PASS | `cd backend && "$PY" -m ruff check app tests evals scripts` | `All checks passed!`, exit 0 | same | |
| P06-E12 | TEST | PASS | `cd backend && "$PY" -c "from app.main import app; print('ok')"` | `ok`, exit 0 | `ok` | |
| P06-E13 | TEST | PASS | `cd frontend && npm run lint && npm run test && npm run build` | lint exit 0; vitest `Test Files 4 passed (4)`, `Tests 10 passed (10)`; build exit 0, `built in 4.04s` | vitest 10 passed; built in 4.02s | |
| P06-E14 | STATIC [G-DEL-EXTRA] | PASS | `test -e extension -o -e backend/create_db_script.py -o -e backend/mock_data/watch-history.json -o -e backend/venv && echo PRESENT` | No output | no output | |
| P06-E15 | LIVE [G-DEL-EXTRA] | PASS-EVIDENCE | `df -h /e` and `df -h /c` | E: 20G used, 431M avail (98%); C: 311G used, 144G avail | Deviated (project moved to C:); df -h /c before 143G avail, after 145G avail | Deviation explained and df -h /c reported, so accepted per the checker rule. E: is below the 1.5G target and near the 300 MB S7 stop line. See owner notes. |
| P06-E16 | STATIC | PASS | `grep -rn "requirements-app" backend --include=*.py --include=*.txt --include=*.ini --include=*.toml` | No output (G-DEP-RM approved) | no output | |
| P06-E17 | STATIC | PASS-EVIDENCE | Diffed my own before/after snapshot (`/tmp/before.txt`, 73 lines; `/tmp/after.txt`, 112 lines) against the current status | Only changes: legacy M lines became D (all on the phase 06 list); `?? backend/requirements-app.txt` removed; 53 new D paths, all on the phase 06 lists; M for requirements.txt, package.json, package-lock.json unchanged | Counts 73 and 112 match; lists summarised by category | Report gives a summary of the before/after lists, not a verbatim `git status --porcelain` paste. The snapshot files are in /tmp, outside the repo. Content matches what is claimed. |

## Global greps
Each grep was run with `$X`. "Due" means the From phase is 06 or lower.

| G-id | Grade | Output (first lines if any) |
|---|---|---|
| G-01 | PASS | (none) |
| G-02 | PASS | (none) |
| G-03 | PASS | (none) |
| G-04 | PASS | (none) |
| G-05 | PASS | (none) |
| G-06 | PASS | (none) |
| G-07 | PASS | (none) |
| G-08 | PASS | (none) |
| G-09 | PASS | (none) |
| G-10 | PASS | (none) |
| G-11 | PASS | (none) |
| G-12 | PASS | (none) (gate approved, so graded normally) |
| G-13 | PASS | (none) (gate approved) |
| G-14 | PASS | (none) (gate approved) |
| G-15 | not due (From 08); hit noted | `frontend/src/components/3d/Avatar.jsx:7: ... modelUrl = "https://models.readyplayer.me/..."`. Phase 08 must remove it. Not graded as FAIL. |
| G-16 | not due (From 09) | (none) |
| G-17 | not due (From 09) | (none) |
| G-18 | not due (From 10) | (none) |

## Scope
- Deletions outside the Delete lists: none. The 53 paths that became deleted during this phase are all on the phase 06 lists (backend legacy paths, `backend/.env.example`, `backend/create_db_script.py`, `backend/mock_data/watch-history.json`, `extension/`). The 18 `frontend/src/` deletions were already in the working tree before this phase and are exactly phase 05's Delete list.
- Do-not-touch warnings: none for this phase. The modified `frontend/src/*` files, `frontend/vite.config.js` and `.gitignore` were last written before phase 06 (mtimes 15:26 to 18:49). After the phase 05 timezone fix (19:00) the only file changed under the scoped paths is the phase 06 report. The phase 06 changes are `backend/requirements.txt`, `frontend/package.json` and `frontend/package-lock.json` (mtimes 21:14-21:15), which the report explains.
- Protected paths: `backend/.env` exists; `backend/logs/` exists. Neither was opened. Nothing under backend/app, alembic, tests, evals, scripts, frontend/src, docs (except reports) or test_data was deleted in this phase.
- Report completeness: ok. All 17 Expected Outcome IDs have a row; `PY=` line present; `Approvals received` line present; before/after status and df lines present.

## FAIL details for the implementer
None.

## For the owner
- E: has 431 MB free (98% used). This is above the 300 MB stop line in S7, but close to it. Note that the repo now lives on C:; the 1.5G target in E15 no longer applies. Free space on C: is 144G.
- The report does not paste the raw `git status --porcelain` output (E17). The counts and category lists match the snapshots. If you want a verbatim record, the snapshot files are at `/tmp/before.txt` and `/tmp/after.txt` (not in the repo).
- G-15 has a remaining hit: `frontend/src/components/3d/Avatar.jsx` still points to a `readyplayer.me` model URL. This is correctly a phase 08 item.
- Owner action from the report stands: rotate the password from the deleted `backend/create_db_script.py` if it was ever used elsewhere. The checker did not open it.
- `docker compose ps` in the repo shows no services, because the running `alterego-db` container was created outside this compose project name. The DB itself is up and healthy on 127.0.0.1:5433, and the pytest run used it.
- My own run left caches and build output: `.pytest_cache` and `__pycache__` (gitignored), `frontend/dist` rebuilt by `npm run build` (not in `git status`), and scratch files `/tmp/chk_*.txt` and `/tmp/chk_del.txt`, `/tmp/chk_bm.txt`, `/tmp/chk_newD.txt` outside the repo. Nothing in the repo was edited except this verdict file.
- npm audit advisories after the uninstall were noted by the implementer and not addressed. This is out of scope for this phase.
