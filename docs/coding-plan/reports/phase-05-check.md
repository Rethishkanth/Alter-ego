# Phase 05 check
Checked: 2026-12-13 18:57 (IST); PY=C:/dev/alterego/venv/Scripts/python.exe (exists, matches report); Docker DB: up (`alterego-db`, healthy, 127.0.0.1:5433)
Approvals in report: `G-ENV, G-DL-EMBED` (no gate is used by phase 05; no `[GATED]` item in its Expected Outcome)
Summary: PASS 14, PASS-EVIDENCE 3, FAIL 0, UNVERIFIABLE 0, UNVERIFIED-LIVE 1, N/A-GATED 0
Verdict: PHASE PASSED (zero FAIL)

## Expected Outcome
| ID | Label | Grade | What I ran or read | Actual result (short) | Report claimed | Note |
|---|---|---|---|---|---|---|
| P05-E01 | STATIC | PASS | `test -f frontend/.eslintrc.cjs && grep -c "react-hooks\|react-refresh" frontend/.eslintrc.cjs` | file exists; count `3` | `3` | |
| P05-E02 | STATIC | PASS | `grep -c "\"test\": \"vitest run\""` and `grep -c "\"vitest\"\|\"jsdom\"\|\"@testing-library/react\"" frontend/package.json` | `1`; `3` | `1`; `3` | Report's reason for pinning vitest 2.x is partly wrong: `npm view vitest@3.2.4` declares vite `^5 \|\| ^6 \|\| ^7`, so 3.x would work with installed vite 5.4.21; only vitest 4 needs vite 6+. Extra `@testing-library/dom` is a justified peer (see Dependencies). |
| P05-E03 | STATIC | PASS | `grep -n "X-Session-Id" frontend/src/api/client.js`; `grep -n "alterego.session" frontend/src/session/store.js` | client.js:30; store.js:1 | same | |
| P05-E04 | STATIC | PASS | `grep -n "127.0.0.1:8000" frontend/src/api/client.js`; `grep -rn "localhost" frontend/src` | client.js:3 (one line); `localhost` no output (rc=1) | same | |
| P05-E05 | STATIC | PASS | G-10 and G-11 (see Global greps) | no output for either | no output | |
| P05-E06 | STATIC | PASS | `grep -rn "React.lazy\|lazy(" frontend/src/App.jsx` | 4 lazy imports (lines 6-9) | four lazy imports | |
| P05-E07 | STATIC | PASS | `grep -rn "role=\"log\"" frontend/src/components/chat`; same for `aria-live="polite"` | MessageList.jsx:23 and :24 | same | |
| P05-E08 | STATIC | PASS | `grep -rn "noopener noreferrer" frontend/src/components/chat/CitationsDrawer.jsx` | line 26 | line 26 | |
| P05-E09 | STATIC | PASS | `test ! -e` loop over the 18 Delete-list paths | 18 of 18 absent; `config/` and `services/` dirs gone | `absent=18` | |
| P05-E10 | STATIC | PASS | `grep -rn "AvatarScene\|3d/Avatar\|readyplayer" frontend/src/pages frontend/src/App.jsx` | no output (rc=1) | no output | |
| P05-E11 | STATIC | PASS | `grep -rn "'/ws'\|\"/ws\"\|'/api'" frontend/vite.config.js` | no output (rc=1) | no output | |
| P05-E12 | TEST | PASS | `cd frontend && npm run lint` | exit 0 (`--max-warnings 0`) | `lint_exit=0` | |
| P05-E13 | TEST | PASS | `cd frontend && npm run test` | `Test Files 4 passed (4)`, `Tests 10 passed (10)`, exit 0 | same | Test names match the plan's list. I read the 4 files: real assertions (fake timers, abort-driven TIMEOUT, href/rel checks), nothing skipped. |
| P05-E14 | TEST | PASS | `cd frontend && npm run build && ls dist/assets \| grep -c "^ChatPage-.*\.js$"` | build exit 0 (built in 4.78s); count `1` (ChatPage-DmvsY4kO.js, 8.36 kB) | same | |
| P05-E15 | LIVE | PASS-EVIDENCE | `curl -s http://127.0.0.1:3000/ \| grep -c "id=\"root\""`. Not re-run as a valid check: 127.0.0.1:3000 refused (curl exit 7). Supplemental GET to `[::1]:3000` (vite pid 4432, predates phase): `1` | Judged on pasted evidence | `1` | CLAIM MISMATCH (server state, not the code): the only listener now is bound to `[::1]`, so the 127.0.0.1 result cannot be reproduced today. |
| P05-E16 | LIVE | PASS-EVIDENCE | Not re-run (OPTIONS is not a GET and port 8000 has no listener). Judged on pasted output. Read `backend/app/main.py:68-71`: CORSMiddleware with `allow_origins=settings.CORS_ORIGINS` (includes 127.0.0.1:3000) | Pasted: `HTTP/1.1 200 OK`, `access-control-allow-origin: http://127.0.0.1:3000` | same | Consistent with the code. |
| P05-E17 | LIVE | PASS-EVIDENCE | Not re-run; judged on pasted output | Pasted: `HTTP/1.1 400 Bad Request`, body `Disallowed CORS origin`, no `access-control-allow-origin` header | same | Expected only "no header"; the 400 status is an extra that Starlette gives, not a problem. |
| P05-E18 | LIVE | UNVERIFIED-LIVE | Judged on pasted report only (no backend running). Partial, see FAIL/owner notes | Witnessed: landing hero and privacy note, EMPTY_HISTORY panel, chat answer with "From your stats" chip, thumbs, reload kept history, inline "Could not reach the backend." Not witnessed: a real UI file upload and its "Kept N watches" summary (curl used instead), processing-to-chat redirect, failure card when the backend is stopped mid-poll (the failure card seen was for a failed job) | `partial` | Counted as UNVERIFIED-LIVE (partial), not PASS-EVIDENCE. The owner must test the missing parts (see For the owner). |

## Global greps
| G-id | Grade | Output (first lines if any) |
|---|---|---|
| G-01 | PASS | no output (`grep -rniI $X "groq" backend frontend/src frontend/package.json`) |
| G-02 | PASS | no output |
| G-03 | PASS | no output |
| G-04 | PASS | no output |
| G-05 | PASS | no output |
| G-06 | PASS | no output |
| G-07 | PASS | no output |
| G-08 | PASS | no output |
| G-09 | PASS | no output |
| G-10 | PASS | no output (also run as E05) |
| G-11 | PASS | no output (also run as E05) |

All greps used the README `$X` exclusion set. No `.env` file was opened.

## Scope
- Deletions outside the Delete lists: none. The only other tracked deletion in `git status` is `backend/routes/proxy.py`, which is on the phase-01 Delete list (phase-01 file, line 193).
- Do-not-touch warnings: none.
  - `backend/`: no file has an mtime newer than `docs/coding-plan/reports/phase-04-fixes.md` (18:37), so nothing in backend changed during this phase. Consistent with the report's "No backend files touched."
  - `extension/`: no git status entries.
  - `frontend/package.json`: diff adds only devDependencies and the `test` script; the `dependencies` block is unchanged. The additions are explained in the report.
  - Kept legacy files (`LipSyncController.js`, `3d/Avatar.jsx`, `AvatarScene.jsx`, `ChatWindow.jsx`): not deleted, not on the do-not-touch list, and the edits were needed (the import of the deleted `config/api.js` and `--max-warnings 0` lint). Allowed. The `/proxy_audio` branch removal in `LipSyncController.js` is phase 01 work, not this phase.
- Report completeness: ok. 18 rows (P05-E01 to E18), `PY=` line present, `Approvals received` line present. Disk line present.

## FAIL details for the implementer
- None.

## For the owner
- **UNVERIFIED-LIVE: P05-E18.** Partial. Settle it with a manual run in your own browser (the pane could not supply a local file). Steps: (1) On `/`, drop `test_data/Takeout.zip` on the dropzone. Expect the "Kept 151 watches of 65 videos" style summary. (2) Watch `/processing` advance and redirect to `/chat`. (3) Ask "How many coding videos did I watch?" and check the "From your stats" chip, then reload and check the history stays. (4) Stop the backend while `/processing` is polling and check that the failure card appears instead of an endless animation. Note: your browser reports `Asia/Calcutta`, so step (2) will fail until the timezone bug below is fixed. Use a session created with a UTC or `Asia/Kolkata` browser timezone to get a clean run.
- **E15 (LIVE, PASS-EVIDENCE):** to re-run on the exact `127.0.0.1` command, start vite with `npm run dev -- --host 127.0.0.1` (port 3000 is free on 127.0.0.1 now) and re-run the curl. Until then the pasted `1` stands.
- **E16/E17 (LIVE, PASS-EVIDENCE):** settle by starting the backend (`AE_LLM_PROVIDER=fake AE_EMBEDDER=hash`) and re-running the two OPTIONS commands. The CORS code agrees with the pasted output.
- **Dependency changes:** `@testing-library/dom` is justified (required peer of `@testing-library/react` 16, which `--legacy-peer-deps` does not install). `vitest` pinned to `^2.1.9` is allowed (it works with vite 5.4.21) but the stated reason is partly wrong: vitest 3.2.4 accepts vite 5. Dev-only; no runtime dependency change. Accept. You may later move to `^3.2.x` with no code change.
- **Edited legacy files:** allowed. Only unused imports/vars were removed, plus the `API_BASE_URL` import redirect (needed because `config/api.js` is deleted). Phase 08 will replace the 3D files.
- **ESLint loosening (not in the plan):** `.eslintrc.cjs` adds `react/no-unknown-property` with an ignore list of `position, intensity, dispose, object`. The rule stays on, but four R3F prop names are exempted. Acceptable for now. Revisit in phase 08, when the 3D code changes.
- **Orphan:** `frontend/src/components/ChatWindow.jsx` is unused now. It is not on the Delete list, so it stays; remove it in a later cleanup.
- **E: disk:** 425 MB free after my checks (above the 300 MB floor). I did not run `npm install`.
- **Timezone bug (reported by implementer): root cause confirmed, not fixed.**
  - Validation and use disagree. `backend/app/api/sessions.py` `SessionCreate._valid_tz` (lines 25-32) checks the zone with Python `zoneinfo`, which accepts the legacy alias `Asia/Calcutta`. `create_session` (lines 36-41) stores the raw string in `sessions.timezone` (`backend/app/repo/models.py:48`).
  - The string is later bound into SQL: `backend/app/services/analysis/overview.py:13` `_LOCAL = "(e.watched_at AT TIME ZONE :tz)"`, called from the profiling stage (`backend/app/services/analysis/pipeline.py:77`). Postgres rejects the name, so the job fails. The same bind is used by stats and the chat tools (not exercised).
  - Verified read-only inside the test DB container: `SELECT now() AT TIME ZONE 'Asia/Calcutta'` gives `ERROR: time zone "Asia/Calcutta" not recognized`. `Asia/Kolkata` works. `pg_timezone_names` contains Kolkata but not Calcutta. Python `ZoneInfo('Asia/Calcutta')` succeeds.
  - **Smallest fix location:** `create_session` in `backend/app/api/sessions.py`. Before `Session(timezone=tz)`, check the name on the same `db` session (`SELECT 1 FROM pg_timezone_names WHERE name = :tz`) and return a 422 when it is absent. Alternatively canonicalise known aliases there (`Asia/Calcutta` to `Asia/Kolkata`). Keep the pydantic validator as it is.
  - Existing rows: a session already stored with `Asia/Calcutta` stays broken. Either update that row (`UPDATE sessions SET timezone='Asia/Kolkata' WHERE timezone='Asia/Calcutta';`, your decision) or delete and recreate the session.
