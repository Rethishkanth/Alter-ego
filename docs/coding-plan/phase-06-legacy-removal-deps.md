# Phase 06: Legacy removal and dependency cleanup

## Goal

The new app (`backend/app`) and the rewritten frontend now cover every legacy route the UI uses. Remove the legacy backend, dead files and unused packages, so the repo contains one backend, one requirements file and no torch/Whisper/Pinecone/WebSocket code. **Everything destructive in this phase is behind approval gates.**

## Prerequisites

- Phase 05 checker verdict has zero FAIL (the frontend no longer calls any legacy route).
- Read the approvals in the orchestrator prompt: `APPROVED: G-DEL-LEGACY`, `APPROVED: G-DEP-RM`, `APPROVED: G-DEL-EXTRA`. Do each task only if its gate line is present. Report every gate as approved or not.

## Safety rules for this phase

S1-S11. Before deleting, run `git status --porcelain` and paste it; delete only paths in the lists below; never delete untracked files you did not create (for example `backend/.env`, `backend/logs/`). Do not `git rm` (no git index changes, S5): use plain file deletion. Never open `backend/.env` while deleting around it.

## Dependencies

### REQUIRES USER APPROVAL (gate G-DEP-RM; see audit-report section 6a)

Backend (the new `backend/requirements.txt` simply omits them; additionally run `pip uninstall` only in the old venv if it still exists and G-DEL-EXTRA is not approved):

| Package | Reason | Source |
|---|---|---|
| `bertopic` | no import | audit 6a |
| `nltk` | no import | audit 6a |
| `replicate` | no import | audit 6a |
| `torch`, `transformers`, `sentence-transformers` | replaced by fastembed + LLM tagging | architecture §5.1 |
| `openai-whisper` | replaced by faster-whisper (phase 07) | owner decision |
| `pinecone` | replaced by pgvector | owner decision |
| `soundfile` | legacy F5 TTS only | architecture §5.1 |
| `websockets` | WebSocket removed (polling) | owner decision |
| `python-dotenv` | pydantic-settings reads `.env.app` | architecture §5.1 |
| `psycopg2-binary` | replaced by psycopg 3 | architecture §5.1 |
| `scikit-learn` | eras cut (decision D7); kNN uses numpy | README D7 |
| `groq` | already removed from the file in phase 01 | owner decision |

Frontend (`npm uninstall --legacy-peer-deps <names>` from `frontend/`):

| Package | Reason | Source |
|---|---|---|
| `@readyplayerme/visage` | zero imports, vendor shut down, missing peers | audit 6a |
| `clsx`, `tailwind-merge` | zero imports | audit 6a |
| `@types/react`, `@types/react-dom` | JavaScript project (decision D9) | audit 6a |
| `axios` | replaced by `src/api/client.js` (phase 05) | architecture §5.1 |
| `html2canvas`, `recharts` | only used by deleted Autopsy components | architecture §5.1 |

Not removed (audit 6a notes): `eslint` + plugins (config added in phase 05), `react-dropzone` (used by the landing page), `framer-motion` (Wrapped slides, D11). `three` is upgraded in phase 08, not here.

## Model needed

None.

---

## Task cards

### P06-T01 Pre-flight

1. `git status --porcelain` (paste).
2. Prove nothing in the new code imports legacy modules: `grep -rnE "^\s*(from|import) (config|database|routes|services|ai_engine|parsers|websocket|middleware|schemas|utils)\b" backend/app backend/tests backend/evals backend/scripts` must print nothing (the new app imports only `app.*`). If it prints anything, fix the import first.
3. Prove the frontend calls no legacy route: `grep -rnE "['\"]/(upload|analyze|ask|voice|autopsy|proxy_audio|static|ws)\b" frontend/src` must print nothing.

### P06-T02 Delete the legacy backend [GATED: G-DEL-LEGACY]

Delete these tracked paths (whole directories where a trailing `/` is shown):

- `backend/main.py`, `backend/setup_db.py`, `backend/test_chat_brief.py`, `backend/test_sentiment.py`, `backend/manual_install_f5_instructions.txt`
- `backend/config/`, `backend/database/`, `backend/routes/`, `backend/services/`, `backend/ai_engine/`, `backend/parsers/`, `backend/websocket/`, `backend/middleware/`, `backend/schemas/` (legacy schemas; the new ones live in `backend/app/schemas/`), `backend/utils/`
- `backend/.env.example` (legacy names such as `PINECONE_API_KEY`; replaced by `backend/.env.app.example`)

Also delete the directory `backend/static/` if it exists and is empty.

### P06-T03 One requirements file [GATED: G-DEP-RM]

1. Overwrite `backend/requirements.txt` with the exact content of `backend/requirements-app.txt`, then delete `backend/requirements-app.txt`.
2. Update every reference to `requirements-app.txt` inside `backend/` (scripts, comments) to `requirements.txt` (`grep -rn "requirements-app" backend` must print nothing afterwards; do not edit `docs/coding-plan/`).
3. `"$PY" -m pip install -r backend/requirements.txt` (no-op expected) and `"$PY" -m pip check`.
4. Frontend: run the `npm uninstall` command for the table above; then `npm run lint`, `npm run test`, `npm run build`.

If G-DEP-RM is not approved: leave `backend/requirements.txt`, `requirements-app.txt` and `package.json` as they are.

### P06-T04 Extra deletions [GATED: G-DEL-EXTRA]

1. Delete `extension/` (dead code, fake icons; decision D5).
2. Delete `backend/create_db_script.py` (contains a password-like comment; decision D13). Do not open or print the file. Add a line to the report: "Owner: rotate that password if it was ever used elsewhere."
3. Delete `backend/mock_data/watch-history.json` (and `backend/mock_data/` if empty).
4. Delete the old venv `backend/venv/` **only after** `"$PY" -c "import app.main"` succeeds from `backend/` with the new venv. Paste `df -h /e` before and after.

### P06-T05 Post-checks

From `backend/`: full `pytest -q` (Docker DB up), `ruff check app tests evals scripts`, `"$PY" -c "from app.main import app; print('ok')"`. Run every global grep from README section 6 that is due by phase 06.

### P06-T06 Report

## Delete list

Exactly the paths named in P06-T02 (G-DEL-LEGACY), P06-T03 (`backend/requirements-app.txt`, G-DEP-RM) and P06-T04 (G-DEL-EXTRA). Nothing else.

## Do not touch

`backend/app/`, `backend/alembic/`, `backend/tests/`, `backend/evals/`, `backend/scripts/`, `frontend/src/` (except nothing), `docs/`, `test_data/`, untracked secret files.

---

## Expected Outcome

| ID | Label | Check | Expected |
|---|---|---|---|
| P06-E01 | STATIC | P06-T01 step 2 grep | No output. |
| P06-E02 | STATIC | P06-T01 step 3 grep | No output. |
| P06-E03 | STATIC [GATED: G-DEL-LEGACY] | `for p in backend/main.py backend/setup_db.py backend/test_chat_brief.py backend/test_sentiment.py backend/manual_install_f5_instructions.txt backend/config backend/database backend/routes backend/services backend/ai_engine backend/parsers backend/websocket backend/middleware backend/schemas backend/utils backend/.env.example; do test -e "$p" && echo "STILL THERE: $p"; done` | No output. |
| P06-E04 | STATIC [GATED: G-DEL-LEGACY] | Global G-12, G-13, G-14 (with `$X`) | No output for each. |
| P06-E05 | STATIC [GATED: G-DEP-RM] | `grep -ciE "^(torch|transformers|sentence-transformers|openai-whisper|pinecone|bertopic|nltk|replicate|soundfile|websockets|python-dotenv|psycopg2-binary|groq|scikit-learn)==" backend/requirements.txt` | `0` |
| P06-E06 | STATIC [GATED: G-DEP-RM] | `grep -ciE "^(fastembed|psycopg(\[binary\])?|pgvector|alembic|ijson|pyyaml)==" backend/requirements.txt` | `6` or more; and `test ! -e backend/requirements-app.txt`. |
| P06-E07 | STATIC [GATED: G-DEP-RM] | `grep -cE "\"(@readyplayerme/visage|clsx|tailwind-merge|@types/react|@types/react-dom|axios|html2canvas|recharts)\"" frontend/package.json` | `0` |
| P06-E08 | STATIC [GATED: G-DEP-RM] | `grep -cE "\"(react-dropzone|framer-motion|eslint)\"" frontend/package.json` | `3` (kept). |
| P06-E09 | TEST | `"$PY" -m pip check` | `No broken requirements found.` |
| P06-E10 | TEST | `cd backend && "$PY" -m pytest -q` (Docker DB up) | Exit 0; no `failed`/`error`. |
| P06-E11 | TEST | `cd backend && "$PY" -m ruff check app tests evals scripts` | Exit 0. |
| P06-E12 | TEST | `cd backend && "$PY" -c "from app.main import app; print('ok')"` | `ok` |
| P06-E13 | TEST | `cd frontend && npm run lint && npm run test && npm run build` | Exit 0. |
| P06-E14 | STATIC [GATED: G-DEL-EXTRA] | `test -e extension -o -e backend/create_db_script.py -o -e backend/mock_data/watch-history.json -o -e backend/venv && echo PRESENT` | No output. |
| P06-E15 | LIVE [GATED: G-DEL-EXTRA] | `df -h /e` | Free space on E: at least 1.5G (old venv removed). |
| P06-E16 | STATIC | `grep -rn "requirements-app" backend --include=*.py --include=*.txt --include=*.ini --include=*.toml` | No output when G-DEP-RM approved; otherwise N/A-GATED. |
| P06-E17 | STATIC | `git status --porcelain` pasted before and after deletions in the report | Present; the "after" list contains only deletions of listed paths plus files changed by P06-T03. |

---

## Phase Report Template

Copy to `docs/coding-plan/reports/phase-06-report.md`:

```markdown
# Phase 06 report
PY=<interpreter path used>
Approvals received: G-DEL-LEGACY=<yes/no> G-DEP-RM=<yes/no> G-DEL-EXTRA=<yes/no>
git status before: <paste>
git status after: <paste>
df -h /e before/after: <paste>

| ID | Status (done/partial/not done/deviated/deferred (gate not approved)) | Evidence (command + actual output, or file:line) | Deviation notes |
|---|---|---|---|
| P06-E01 | | | |
| P06-E02 | | | |
| P06-E03 | | | |
| P06-E04 | | | |
| P06-E05 | | | |
| P06-E06 | | | |
| P06-E07 | | | |
| P06-E08 | | | |
| P06-E09 | | | |
| P06-E10 | | | |
| P06-E11 | | | |
| P06-E12 | | | |
| P06-E13 | | | |
| P06-E14 | | | |
| P06-E15 | | | |
| P06-E16 | | | |
| P06-E17 | | | |

## Files changed (created / modified / deleted)
## Decisions made during the phase
## Owner actions (e.g. rotate the password from create_db_script.py if reused)
## Blockers / questions for the owner
```
