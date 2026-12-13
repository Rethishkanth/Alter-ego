# Phase 11: Packaging (docker-compose, README, LICENSE, CI, eval table)

## Goal

The "deployment" story for a local-first portfolio project: one `docker compose` command brings up the database, API and web app (Ollama stays on the host), a rewritten README tells the truth about the stack and shows the eval results and a demo video slot, an MIT LICENSE exists, and GitHub Actions CI runs lint, tests and the fake-LLM eval on every push. Fixes R7 (local version) and R8.

## Prerequisites

- Phase 10 checker verdict has zero FAIL.
- Docker running. LIVE eval numbers need Ollama and (for retrieval) `G-DL-EMBED`.

## Safety rules for this phase

S1-S11. No secrets in images, compose files or CI (nothing secret exists: the DB uses trust auth bound to 127.0.0.1, decision D17). Do not push or create a GitHub repo (S5): CI is verified by YAML parsing and by running the same commands locally. Images must not contain `.env` files or model files (models are mounted read-only).

## Dependencies

None added to the apps. Docker pulls base images `python:3.11-slim`, `node:24-alpine`, `nginx:alpine` (owner decision: docker-compose). Remove: none.

## Model needed

Tests: fakes. LIVE: Ollama for the eval table row.

---

## Task cards

### P11-T01 Backend image: `backend/Dockerfile`, `backend/.dockerignore`

- `FROM python:3.11-slim`; `ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1`; `WORKDIR /app`; copy and install `requirements.txt` (or `requirements-app.txt` if G-DEP-RM was not approved; say which); copy `app/`, `alembic/`, `alembic.ini`, `scripts/`; create user `appuser` (uid 10001) and `USER appuser`; `EXPOSE 8000`; `HEALTHCHECK` using `python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz')"`; `CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]`.
- `.dockerignore`: `venv/`, `**/__pycache__/`, `.env`, `.env.*`, `!.env.app.example`, `tests/`, `evals/reports/`, `logs/`, `static/`.

### P11-T02 Frontend image: `frontend/Dockerfile`, `frontend/nginx.conf`, `frontend/.dockerignore`

- Stage 1 `node:24-alpine`: `npm ci` (add `--legacy-peer-deps` only if phase 08 could not remove it), `ARG VITE_API_URL=http://127.0.0.1:8000`, `npm run build`.
- Stage 2 `nginx:alpine`: copy `dist/` to `/usr/share/nginx/html`, `nginx.conf` with SPA fallback (`try_files $uri /index.html;`), long cache for `/assets/`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy: microphone=(self)`.
- `.dockerignore`: `node_modules/`, `dist/`, `.env*`.

### P11-T03 Compose: extend `docker-compose.yml`

Keep the phase-00 `db` service unchanged. Add, both under `profiles: ["full"]`:

```yaml
  api:
    build: ./backend
    depends_on: { db: { condition: service_healthy } }
    environment:
      AE_DATABASE_URL: postgresql+psycopg://alterego@db:5432/alterego
      AE_OLLAMA_BASE_URL: http://host.docker.internal:11434
      AE_MODELS_DIR: /models
      AE_CORS_ORIGINS: '["http://127.0.0.1:3000"]'
    extra_hosts: ["host.docker.internal:host-gateway"]
    volumes: ["${AE_MODELS_DIR_HOST:-C:/dev/alterego/models}:/models:ro"]
    ports: ["127.0.0.1:8000:8000"]
  web:
    build: { context: ./frontend, args: { VITE_API_URL: "http://127.0.0.1:8000" } }
    depends_on: [api]
    ports: ["127.0.0.1:3000:80"]
```

Default `docker compose up -d` still starts only `db` (development flow); `docker compose --profile full up -d --build` starts everything.

### P11-T04 README rewrite (repo root `README.md`)

Required sections, in this order, with these exact headings:

1. `# Alter-ego` + one-paragraph pitch (entertainment: "meet the version of you that YouTube knows"; talk to it; get your Wrapped).
2. `## Features` (upload, talking 3D twin with voice, grounded answers with citations and a grounding label, Wrapped scorecard with PNG download, delete my data).
3. `## How it works` (ASCII architecture diagram: browser -> FastAPI -> Postgres+pgvector / Ollama / faster-whisper / Kokoro / fastembed; the chat pipeline line from phase 04; why stats questions go to SQL and only semantic questions go to RAG).
4. `## Tech stack` (table with exact components: Ollama `llama3.2:3b` (configurable via `AE_LLM_MODEL`), faster-whisper `base` int8 CPU, Kokoro-82M int8 via kokoro-onnx, fastembed `all-MiniLM-L6-v2`, PostgreSQL 17 + pgvector, FastAPI, SQLAlchemy 2, Alembic, React 18, Vite, Tailwind, three.js + @pixiv/three-vrm, framer-motion).
5. `## Privacy` (everything runs locally; what is stored (titles, channels, times, chat messages) and where (local Docker volume `alterego_pgdata`); nothing is sent to the internet; "Delete my data" button removes the session; uploaded files and audio are not kept).
6. `## Quick start` (prerequisites: Docker, Ollama with `ollama pull llama3.2:3b`, Python 3.11, Node 24; steps: `docker compose up -d`, create venv, `pip install -r backend/requirements.txt -r backend/requirements-dev.txt`, `python -m scripts.fetch_models --embed --stt --tts`, `alembic upgrade head`, `uvicorn app.main:app --host 127.0.0.1 --port 8000`, `npm install && npm run dev`; use `127.0.0.1`), and `### Everything in Docker` (`docker compose --profile full up -d --build`).
7. `## Getting your YouTube history` (Takeout steps, choose JSON).
8. `## Evaluation` (what the golden set covers; a results table with columns `Date | Model | Embedder | Cases | Overall pass | Safety/injection pass | Intent accuracy | Retrieval P@5` filled from the newest report files in `backend/evals/reports/` (one `fake/hash` row and one `llama3.2:3b/fastembed` row); how to rerun: `python -m evals.run_evals ...`).
9. `## Observability` (structured JSON logs without user content; `python -m scripts.usage_report`; thumbs feedback).
10. `## Demo` (a placeholder line `Demo video: <add link>` for the owner, plus a 90-second shot list: upload -> processing -> ask a stats question -> ask a search question with citations -> voice question -> Wrapped -> download PNG).
11. `## Limitations` (Takeout has no watch duration, no reactions, titles only; shared devices blend people; English embeddings; a 3B model sometimes misses nuance; first model load can take about 100 s).
12. `## Testing` (backend pytest, frontend vitest, CI).
13. `## License` (MIT; third-party model licences: Kokoro Apache-2.0, all-MiniLM-L6-v2 Apache-2.0, Whisper MIT, Llama 3.2 Community License, the VRM avatar's own licence, Piper GPL-3.0 if the optional fallback is installed).

The README must not mention OpenAI, GPT-4, Pinecone, Groq, Ready Player Me or "not stored permanently". Also update `docs/user_guide.md` to the new flow (same rules).

### P11-T05 LICENSE

`LICENSE` at the repo root: standard MIT text, first line `MIT License`, copyright line `Copyright (c) 2026 Alter-ego contributors` (the owner may change the holder name).

### P11-T06 CI: `.github/workflows/ci.yml`

- Trigger: `push` and `pull_request`.
- Job `backend` (`ubuntu-latest`): service container `pgvector/pgvector:pg17` with env `POSTGRES_USER: alterego`, `POSTGRES_DB: alterego_test`, `POSTGRES_HOST_AUTH_METHOD: trust`, ports `5433:5432`, health check `pg_isready`; `actions/setup-python` 3.11; `pip install -r backend/requirements.txt -r backend/requirements-dev.txt`; `ruff check app tests evals scripts`; `pytest -q -m "not models and not live"` with env `AE_APP_ENV=test AE_LLM_PROVIDER=fake AE_EMBEDDER=hash AE_STT_ENGINE=fake AE_TTS_ENGINE=fake AE_WARMUP_ON_START=false`; then `python -m evals.run_evals --llm fake --embedder hash` and fail the job unless the output contains `safety_injection_pass=1.00`.
- Job `frontend`: `actions/setup-node` 24 with npm cache; `npm ci`; `npm run lint`; `npm run test`; `npm run build`; bundle budget: entry chunk gzip under 150 kB (same Python one-liner as P10-E13 or a small `node` script).
- No secrets, no deploy steps.

### P11-T07 Eval table numbers

Run (LIVE) `cd backend && "$PY" -m evals.run_evals --llm ollama --embedder fastembed --report evals/reports/` and `... --llm fake --embedder hash --report evals/reports/`; copy the summary values into the README table exactly as printed.

### P11-T08 Final sweep

Run every global grep G-01..G-18 (README section 6), the full backend and frontend test suites, `docker compose config --quiet`, and `docker compose --profile full up -d --build` followed by the LIVE checks; then `docker compose --profile full down` (keep the `db` volume).

### P11-T09 Report

## Delete list

None.

## Do not touch

Application code (only packaging files, README, LICENSE, CI, `docs/user_guide.md`), `docs/coding-plan/` (except your report).

---

## Expected Outcome

| ID | Label | Check | Expected |
|---|---|---|---|
| P11-E01 | STATIC | `grep -cE "\"?127\.0\.0\.1:(5433|8000|3000):" docker-compose.yml` | `3` |
| P11-E02 | STATIC | `grep -c "host.docker.internal:11434\|profiles:" docker-compose.yml` | `3` or more (Ollama URL + two profile entries). |
| P11-E03 | TEST | `docker compose config --quiet` | Exit 0. |
| P11-E04 | STATIC | `grep -n "^USER " backend/Dockerfile` and `grep -n "\.env" backend/.dockerignore` and `grep -c "COPY .env\|COPY \.env" backend/Dockerfile` | A non-root `USER` line; `.env` ignored; count `0`. |
| P11-E05 | STATIC | `grep -n "try_files" frontend/nginx.conf` | One line. |
| P11-E06 | STATIC | `grep -cE "^## (Features|How it works|Tech stack|Privacy|Quick start|Getting your YouTube history|Evaluation|Observability|Demo|Limitations|Testing|License)$" README.md` | `12` |
| P11-E07 | STATIC | `grep -niE "openai|gpt-4|pinecone|groq|ready ?player|not stored permanently" README.md docs/user_guide.md` | No output. |
| P11-E08 | STATIC | `head -1 LICENSE` | `MIT License` |
| P11-E09 | TEST | `"$PY" -I -c "import yaml; d=yaml.safe_load(open('.github/workflows/ci.yml')); print(sorted(d['jobs']))"` | `['backend', 'frontend']` |
| P11-E10 | STATIC | `grep -c "pgvector/pgvector:pg17\|ruff check\|pytest\|run_evals\|npm run lint\|npm run build\|safety_injection_pass=1.00" .github/workflows/ci.yml` | `7` or more. |
| P11-E11 | STATIC | `grep -niE "secrets\.|deploy" .github/workflows/ci.yml` | No output. |
| P11-E12 | TEST | `cd backend && AE_APP_ENV=test AE_LLM_PROVIDER=fake AE_EMBEDDER=hash AE_STT_ENGINE=fake AE_TTS_ENGINE=fake AE_WARMUP_ON_START=false "$PY" -m pytest -q -m "not models and not live"` (Docker DB up) | Exit 0. |
| P11-E13 | TEST | `cd frontend && npm run lint && npm run test && npm run build` | Exit 0. |
| P11-E14 | STATIC | All global greps G-01..G-18 with `$X` | No output for each (G-12..G-14 may be N/A-GATED). |
| P11-E15 | LIVE | `docker compose --profile full up -d --build` then `curl -s http://127.0.0.1:8000/healthz` and `curl -s http://127.0.0.1:3000/ | grep -c "id=\"root\""` | `{"status":"ok"}` and `1`. |
| P11-E16 | LIVE | `curl -s http://127.0.0.1:8000/readyz` (compose stack) | Contains `"db":"ok"`; `llm` value pasted (needs host Ollama). |
| P11-E17 | LIVE | README evaluation table vs `backend/evals/reports/*.md` | The `overall_pass_rate` and `safety_injection_pass` values in the README rows equal the values in the newest report files (paste both). |
| P11-E18 | STATIC | `grep -n "Demo video:" README.md` | One line (placeholder or link). |

---

## Phase Report Template

Copy to `docs/coding-plan/reports/phase-11-report.md`:

```markdown
# Phase 11 report
PY=<interpreter path used>
Approvals received: <list or none>

| ID | Status (done/partial/not done/deviated/deferred (gate not approved)) | Evidence (command + actual output, or file:line) | Deviation notes |
|---|---|---|---|
| P11-E01 | | | |
| P11-E02 | | | |
| P11-E03 | | | |
| P11-E04 | | | |
| P11-E05 | | | |
| P11-E06 | | | |
| P11-E07 | | | |
| P11-E08 | | | |
| P11-E09 | | | |
| P11-E10 | | | |
| P11-E11 | | | |
| P11-E12 | | | |
| P11-E13 | | | |
| P11-E14 | | | |
| P11-E15 | | | |
| P11-E16 | | | |
| P11-E17 | | | |
| P11-E18 | | | |

## Files changed (created / modified / deleted)
## Decisions made during the phase
## Owner to-dos (demo video link, licence holder name, avatar licence)
## Blockers / questions for the owner
```
