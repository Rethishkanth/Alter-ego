# Phase 09 check
Checked: 2026-12-13 22:05 IST; PY=C:/dev/alterego/venv/Scripts/python.exe; Docker DB: up (container `alterego-db`, pgvector/pgvector:pg17, healthy, 127.0.0.1:5433; `docker compose ps` shows nothing because the container was not started by this compose project, and `docker compose up -d db` returned a name conflict, so I did not change anything)
Approvals in report: G-DL-FONT no (Pillow default font used; no font downloaded)
Summary: PASS 12, PASS-EVIDENCE 2, FAIL 0, UNVERIFIABLE 0, UNVERIFIED-LIVE 1, N/A-GATED 0
Verdict: PHASE PASSED (zero FAIL)

## Expected Outcome
| ID | Label | Grade | What I ran or read | Actual result (short) | Report claimed | Note |
|---|---|---|---|---|---|---|
| P09-E01 | STATIC | PASS | `grep -c "def compute_metrics" backend/app/services/scorecard/metrics.py` | `1` | `1` | |
| P09-E02 | STATIC | PASS | `grep -c` on archetypes.py (plan command) | `20` | `20` | Target is 10 or more. |
| P09-E03 | STATIC | PASS | plan grep on scorecard dir + WrappedPage.jsx | no output (exit 1) | no output | |
| P09-E04 | STATIC | PASS | G-16 and G-17 greps (see Global greps) | no output | no output | |
| P09-E05 | STATIC | PASS | plan grep on backend/app/api/scorecard.py | line 62: `'attachment; filename="alterego-wrapped.png"'` | same | |
| P09-E06 | STATIC | PASS | plan grep on backend/app/services/scorecard | no output | no output | Renderer has no network imports. |
| P09-E07 | STATIC | PASS | plan grep on WrappedPage.jsx; read the file | lines 2 and 49 (`useReducedMotion`); `motionProps` is `{}` when `reduceMotion` is true, so no slide animation | same | Code-level only; the live behaviour is in P09-E15. |
| P09-E08 | TEST | PASS | `pytest -q` on the four unit files | `32 passed in 1.10s`, exit 0 | `32 passed` | |
| P09-E09 | TEST | PASS | `pytest -q tests/integration/test_scorecard.py` (Docker DB up) | `6 passed in 4.59s`, exit 0 | `6 passed` | Fixture archetype (comfort_rewatcher, trait self_improver), events 151, unique_videos 65, most_rewatched 7, night_share 0.32, PNG route headers, no session titles in payload, one LLM call on repeat views: all covered and passing. |
| P09-E10 | TEST | PASS | `pytest -q` (full backend) | `355 passed in 47.56s`, exit 0 | `355 passed` | |
| P09-E11 | TEST | PASS | `ruff check app tests evals scripts` | `All checks passed!`, exit 0 | same | |
| P09-E12 | TEST | PASS | `npm run lint`, `npm run test`, `npm run build` in frontend | lint exit 0; vitest `Test Files 10 passed (10)`, `Tests 27 passed (27)` incl. `WrappedPage.test.jsx (2 tests)`; build exit 0 (`built in 7.00s`) | same | Build rewrote the gitignored `frontend/dist/`. Large-chunk warning (WrappedPage chunk 106 kB, AvatarStage 1 MB) is for phase 10, not a failure. |
| P09-E13 | LIVE | PASS-EVIDENCE | Server on 127.0.0.1:8000 does not answer (`GET /v1/health` -> 000), so no re-run. Read the pasted evidence and checked the fixture numbers against section 3.7 | Pasted: primary `"key": "comfort_rewatcher"`, trait `self_improver`, `captions_source` `llm`, events 151, unique_videos 65, night_share 0.3245, rewatch_ratio 0.5667. All match the fixture ground truth. The same archetype and metrics are also asserted by P09-E09 | same | Evidence is a summary of the JSON, not the raw curl output, but it is concrete and matches. The LLM (Ollama llama3.2:3b) is up on 127.0.0.1:11434. |
| P09-E14 | LIVE | PASS-EVIDENCE | Server down, so judged from pasted evidence. I also rendered a sample payload in memory (no file written) with the venv Pillow, `render_card`: `PNG (1080, 1350)`, bytes start with `\x89PNG` | Pasted: `PNG (1080, 1350)`; headers `content-disposition: attachment; filename="alterego-wrapped.png"`, `cache-control: private, no-store`, `content-type: image/png`. Matches | same | Layout check (footer overlap fixed) is visual and only reported; the route behaviour is covered by P09-E09. Pillow is 13.0.0 in the venv. |
| P09-E15 | LIVE | UNVERIFIED-LIVE | Read the report's browser observations. Read WrappedPage.jsx (reduced-motion branch, download code path). Checked App.jsx route | Pasted and concrete: slides advanced with ArrowRight; last slide shows "Download image"; anchor with `download="alterego-wrapped.png"` and a `blob:` href. Reduced-motion NOT verified live (the implementer could not emulate it). Download was observed as an anchor click, not a saved file on disk | Partial; reduced-motion code-verified only | Partial evidence, no FAIL. Acceptable only as an owner-accepted gap (see For the owner). |

## Global greps
| G-id | Grade | Output (first lines if any) |
|---|---|---|
| G-01 (groq) | PASS | no output |
| G-02 (devil) | PASS | no output |
| G-03 (proxy_audio) | PASS | no output |
| G-04 (confidence 1.0) | PASS | no output |
| G-05 (Analysis unavailable) | PASS | no output |
| G-09 (exception text to clients) | PASS | no output |
| G-06 (cloud-only machinery) | PASS | no output |
| G-07 (port 5432) | PASS | no output |
| G-08 (print in app) | PASS | no output |
| G-10 (WebSocket in frontend) | PASS | no output |
| G-11 (axios in frontend) | PASS | no output |
| G-12 (pinecone) [GATED: G-DEL-LEGACY] | PASS | no output (G-DEL-LEGACY was approved in the phase 06 report) |
| G-13 (legacy heavy ML imports) [GATED: G-DEL-LEGACY] | PASS | no output |
| G-14 (websocket in backend) [GATED: G-DEL-LEGACY] | PASS | no output |
| G-15 (readyplayer) | PASS | no output |
| G-16 (html2canvas / recharts) | PASS | no output |
| G-17 (share links) | PASS | no output |

Control: the same `$X` set finds `def compute_metrics` and `Content-Disposition`, so the empty results are not a broken grep.

## Scope
- Deletions outside the Delete lists: none. Phase 09's own Delete list is "None". The 76 deleted paths in `git status` are all named on the Delete lists of phase 01 (`backend/routes/proxy.py`), phase 05 (frontend pages, services, config, hooks and Autopsy components), phase 06 (legacy backend, `.env.example`, `create_db_script.py`, `mock_data`, `extension/`), phase 07 (`useSpeech.js`) or phase 08 (`AvatarScene.jsx`, `3d/Avatar.jsx`, `LipSyncController.js`). Phase 09 deleted nothing.
- Do-not-touch warnings: none. Git cannot isolate this because `backend/app/`, `frontend/src/avatar/` and the other new trees are untracked as a whole, so I used file mtimes against `phase-08-check.md` (21:54). `backend/app/services/chat/*` last changed 18:59 and `alembic/versions/0001_initial.py` 15:42, so neither was touched in phase 09. The files changed after 21:54 are exactly the set in the report's "Files changed" list, plus `phase-09-report.md`.
- Staging and safety: `git diff --cached --name-only` is empty. `backend/.env` and `backend/logs/` both exist (exist-test only, not opened). No font file under `backend/` (G-DL-FONT respected). No stray `w.png`. `.gitignore` only adds ignore lines (`backend/static/`, `backend/.env.app`, `backend/evals/reports/*.json`).
- Report completeness: ok. All 15 P09-E rows are present, `PY=` and `Approvals received:` lines exist. No CLAIM MISMATCH: every test count, grep result and file path the report gives matches my run.

## FAIL details for the implementer
None.

## For the owner
- P09-E15 is UNVERIFIED-LIVE (partial). Reduced-motion is only code-verified (`motionProps` is empty when `useReducedMotion()` is true). To settle it: open `/wrapped` in Chrome with the OS or DevTools "prefers-reduced-motion: reduce" setting and confirm the slides switch without animation, then click "Download image" and confirm `alterego-wrapped.png` appears in Downloads.
- P09-E13 and P09-E14 are PASS-EVIDENCE, not re-runs: the API on 127.0.0.1:8000 was not running, and I was not allowed to start it. The re-run is two read-only GETs (`/v1/scorecard` and `/v1/scorecard.png`) once the API is up.
- Deviations (acceptable with your decision, none graded FAIL):
  - "See my Wrapped" on the processing-complete state is missing. `ProcessingPage.jsx` (lines 22-23) redirects to `/chat` as soon as the job is ready, so such a link would never show. The link is in the chat header (`ChatPage.jsx` line 59). Accept, or ask for a link on ProcessingPage before the redirect.
  - Pillow default font used (G-DL-FONT not approved). The card is plainer, but it is valid under the gate.
  - `category_mix` extra metric: needed because archetype rules use category shares beyond the top 5. Acceptable (superset of the spec).
  - `pillow==13.0.0` pinned: matches the venv install. Acceptable.
  - `ChatGuard` renamed to `ReadyGuard`: same behaviour, used by `/chat` and `/wrapped` (`App.jsx` lines 16, 32-33). Acceptable.
- Minor observations (not in the plan, no action required for this phase):
  - WrappedPage download calls `URL.revokeObjectURL` right after `link.click()`. Fine in Chromium; a slower browser could cut the download, so re-check it in E15.
  - `GET /v1/scorecard` writes the cache to `profiles.scorecard` (a GET with a DB commit). Intended as a cache, so acceptable.
  - Caption headline limit: the prompt asks for 8 words, the check allows 14. Harmless.
- Side effects of this check: `npm run build` rewrote the gitignored `frontend/dist/`. `docker compose up -d db` made no change (name conflict). The verdict file is the only file I created.
- Implementer side effect (allowed by S11, for your information): the report says the live session was removed with `DELETE /v1/sessions/me` on 127.0.0.1:8000.
