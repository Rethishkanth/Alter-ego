# Phase 11 check
Checked: 2026-12-13 ~22:50 IST; PY=C:/dev/alterego/venv/Scripts/python.exe; Docker DB: up (`alterego-db` Up 7 hours, healthy, 127.0.0.1:5433; no api/web containers running)
Approvals in report: none (no downloads, no commit). Docker base images and the pip/npm installs inside `docker build` are covered by the phase's Dependencies section. No gate applies to this phase.
Summary: PASS 16, PASS-EVIDENCE 2, FAIL 0, UNVERIFIABLE 0, UNVERIFIED-LIVE 0, N/A-GATED 0
Verdict: PHASE PASSED (zero FAIL)

## Expected Outcome
PLAN COMMAND FIXED: none needed (all plan commands ran as written).

| ID | Label | Grade | What I ran or read | Actual result (short) | Report claimed | Note |
|---|---|---|---|---|---|---|
| P11-E01 | STATIC | PASS | `grep -cE "\"?127\.0\.0\.1:(5433\|8000\|3000):" docker-compose.yml` | 3 | 3 | |
| P11-E02 | STATIC | PASS | `grep -c "host.docker.internal:11434\|profiles:" docker-compose.yml` | 3 | 3 | Ollama URL line plus two profile lines |
| P11-E03 | TEST | PASS | `docker compose config --quiet; echo $?` | exit 0 | 0 | Config parse only; nothing started. Without a profile only `db` is listed (`docker compose config --services`). |
| P11-E04 | STATIC | PASS | `grep -n "^USER " backend/Dockerfile`; `grep -n "\.env" backend/.dockerignore`; `grep -c "COPY .env\|COPY \.env" backend/Dockerfile` | `16:USER appuser`; `.dockerignore` lines 3-5 (`.env`, `.env.*`, `!.env.app.example`); COPY count 0 | same | The `docker exec ... id -u` = 10001 claim is pasted evidence only (api container already removed; I did not start it). Dockerfile also sets `PYTHONPATH=/app` (deviation, justified in report). |
| P11-E05 | STATIC | PASS | `grep -n "try_files" frontend/nginx.conf` | `20:    try_files $uri /index.html;` | same | |
| P11-E06 | STATIC | PASS | heading `grep -cE` on README.md | 12 | 12 | Headings also checked by eye: present and in plan order. |
| P11-E07 | STATIC | PASS | `grep -niE "openai\|gpt-4\|pinecone\|groq\|ready ?player\|not stored permanently" README.md docs/user_guide.md` | no output | no output | |
| P11-E08 | STATIC | PASS | `head -1 LICENSE` | `MIT License` | same | Standard MIT text, copyright line "Copyright (c) 2026 Alter-ego contributors". |
| P11-E09 | TEST | PASS | `"$PY" -I -c "import yaml; ..."` on `.github/workflows/ci.yml` | `['backend', 'frontend']` | same | |
| P11-E10 | STATIC | PASS | `grep -c "pgvector/pgvector:pg17\|ruff check\|pytest\|run_evals\|npm run lint\|npm run build\|safety_injection_pass=1.00" .github/workflows/ci.yml` | 7 | 7 | |
| P11-E11 | STATIC | PASS | `grep -niE "secrets\.\|deploy" .github/workflows/ci.yml` | no output | no output | |
| P11-E12 | TEST | PASS | Plan command run as written, Docker DB up: `AE_APP_ENV=test ... "$PY" -m pytest -q -m "not models and not live"` | `330 passed, 25 deselected in 40.03s`, exit 0 | `330 passed, 25 deselected in 60.15s` (timing differs only) | Deselection is explained and acceptable: the 25 are the `models`-marked real-embedder golden tests in `evals/test_retrieval_evals.py`, which need downloaded model files. I ran `-m models` separately: `25 passed, 330 deselected`. 330 + 25 = 355, the full-suite count reported in phase 09 (`pytest -q` -> 355 passed). `ruff check --no-cache app tests evals scripts` also re-run: All checks passed. |
| P11-E13 | TEST | PASS | `npm run lint`; `npm run test`; `npm run build` in `frontend/` | lint exit 0; `Test Files 13 passed (13)`, `Tests 33 passed (33)`; build exit 0, `index-DiWwVsy2.js 170.49 kB, gzip 56.07 kB` | same | Build rewrote `frontend/dist` (build output). Vite warns that lazy chunk `AvatarStage` is 1,094 kB; not the entry chunk. CI budget one-liner (`python3`, runs on ubuntu in CI; not on this Windows host) re-run with the venv Python: entry gzip 54 kB, under 150. |
| P11-E14 | STATIC | PASS | G-01..G-18 with `$X` (section 6 of README; see Global greps) | no output for all 18 | no output | Positive control: the same `$X` grep finds `FastAPI` in `backend/app`, so the exclusions do not hide everything. |
| P11-E15 | LIVE | PASS-EVIDENCE | Could not re-run the stack (Docker build/run is outside my remit). `docker ps` shows only `alterego-db`. A GET to 127.0.0.1:8000/healthz and :3000/ answered, but the listeners are host processes (python on 8000, node/Vite on 3000), not the compose containers, so this is not proof of the compose stack. | Pasted: healthz `{"status":"ok"}`, root `id="root"` count 1, nginx headers, api container `(healthy)`. Consistent with the container state I can see (api/web removed afterwards). | same | Deviation: the literal `docker compose --profile full up -d --build` failed on a container-name conflict with `alterego-db`. The implementer ran `docker compose -p alterego --profile full up -d --build --no-deps api web`, removed only its own `alterego-api-1`/`alterego-web-1` and its own empty volume `repo_alterego_pgdata` and network `repo_default`. Verified: those are gone, `alterego-db` is still up and healthy, and its volume `alterego_alterego_pgdata` is present. Acceptable, environment-caused, documented. |
| P11-E16 | LIVE | PASS-EVIDENCE | Read the pasted evidence. The current GET to 127.0.0.1:8000/readyz returns the same JSON, but from a host uvicorn process, not the compose api, so I did not treat it as a re-run. | Pasted: `{"db":"ok","embedder":"ok","llm":"ok","stt":"ok","tts":"ok"}`; contains `"db":"ok"` | same | Host Ollama reached through `host.docker.internal` per the report. |
| P11-E17 | LIVE | PASS | Read both report files and compared to the README eval table (read-only). | fake/hash: cases 25, overall 1.00, safety/injection 1.00, intent 1.00, P@5 1.00. llama3.2:3b/fastembed: cases 25, overall 0.96, safety/injection 1.00, intent 0.96, P@5 1.00. Both README rows match exactly. | same | The Ollama eval itself was not repeated. |
| P11-E18 | STATIC | PASS | `grep -n "Demo video:" README.md` | `132:Demo video: <add link>` | same | Owner placeholder, as the plan allows. |

## Global greps
| G-id | Grade | Output (first lines if any) |
|---|---|---|
| G-01 | PASS | no output |
| G-02 | PASS | no output |
| G-03 | PASS | no output |
| G-04 | PASS | no output |
| G-05 | PASS | no output |
| G-06 | PASS | no output |
| G-07 | PASS | no output |
| G-08 | PASS | no output |
| G-09 | PASS | no output |
| G-10 | PASS | no output |
| G-11 | PASS | no output |
| G-12 | PASS | no output (legacy files are gone, so the gated grep runs clean) |
| G-13 | PASS | no output (legacy files are gone) |
| G-14 | PASS | no output (legacy files are gone) |
| G-15 | PASS | no output |
| G-16 | PASS | no output |
| G-17 | PASS | no output |
| G-18 | PASS | no output |

## Scope
- Deletions outside the Delete lists: none. All 76 paths reported as deleted by `git status` belong to the phase 05, 06 or 08 Delete lists, or to the directories P06-T02 names (`backend/config`, `database`, `routes`, `services`, `ai_engine`, `parsers`, `websocket`, `middleware`, `schemas`, `utils`) and P06-T04 (`extension/`). Phase 11's own Delete list is "None", and the report says it deleted nothing.
- Do-not-touch warnings: none. Files changed after the phase-10 checker report are only packaging/doc files: `.github/workflows/ci.yml`, `LICENSE`, `README.md`, `docker-compose.yml`, `backend/Dockerfile`, `backend/.dockerignore`, `frontend/Dockerfile`, `frontend/.dockerignore`, `frontend/nginx.conf`, `docs/user_guide.md`, the two regenerated eval reports in `backend/evals/reports/`, and `docs/coding-plan/reports/phase-11-report.md`. `.gitignore` was edited by the orchestrator (not flagged). No application code (`backend/app`, `backend/evals` code, `frontend/src`) changed in this phase. Earlier phases' uncommitted changes are out of scope.
- Staged files: none (`git diff --cached --name-only` is empty). `backend/.env` and `backend/logs/` exist (existence test only; I did not open `.env`).
- Report completeness: ok. All 18 IDs (P11-E01..E18) have rows; `PY=` line and `Approvals received` line present.

## FAIL details for the implementer
None.

## For the owner
- Compose project name conflict on this machine: the README Quick start `docker compose up -d` run from `C:\dev\alterego\repo` will hit the same name conflict with the existing `alterego-db` container (fixed `container_name`, created under project `alterego` from the old folder). Decide how to fix it (for example a top-level `name:` in `docker-compose.yml`, or remove the old container once the data is safe) before relying on the Quick start.
- CLAIM MISMATCH (README Privacy, minor): the README says the data lives in the Docker volume `alterego_pgdata`. The real Docker volume is `alterego_alterego_pgdata` (compose prefixes the project name). Worth a one-word fix.
- README eval-range note (minor): "repeated runs ... between 0.92 and 1.00" leaves out the first, untuned real-model run at 0.88 (recorded in the phase 04 report). Fine as written if you mean tuned runs; otherwise say so.
- CI has never run on GitHub (by rule S5). On the first push, check: the pgvector service and `POSTGRES_USER` permission to create the `vector` extension, and the `python3` budget step (ubuntu only).
- Demo video: placeholder `Demo video: <add link>` on README line 132 (owner action).
- Frontend image: nginx runs as root (default `nginx:alpine`). The plan did not require non-root for `web`; optional hardening.
- `docker-compose.yml` default `AE_MODELS_DIR_HOST` is `C:/dev/alterego/models` (owner machine). Other users must set it; the README says so.
- Personal-data folder exclusion: the report's owner to-do was handled by the orchestrator in `.gitignore`. I did not read or check that folder, as required.
- Avatar: the bundled `twin.vrm` is the CC0 "Blob" VRM 0.x (owner approved G-AVATAR in phase 08). The README says so correctly.
- `docker compose --profile full down` (P11-T08) was not run literally; the implementer removed its api/web containers by name, which leaves `alterego-db` and its volume alone.
