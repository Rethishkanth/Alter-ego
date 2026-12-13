# Phase 11 report
PY=C:/dev/alterego/venv/Scripts/python.exe
Approvals received: none (no downloads, no commit). Docker base images and the pip/npm installs inside `docker build` are covered by the phase's Dependencies section.

| ID | Status | Evidence | Deviation notes |
|---|---|---|---|
| P11-E01 | done | `grep -cE "\"?127\.0\.0\.1:(5433\|8000\|3000):" docker-compose.yml` -> `3` | |
| P11-E02 | done | `grep -c "host.docker.internal:11434\|profiles:" docker-compose.yml` -> `3` | |
| P11-E03 | done | `docker compose config --quiet; echo $?` -> `0` | |
| P11-E04 | done | `grep -n "^USER " backend/Dockerfile` -> `16:USER appuser`; `grep -n "\.env" backend/.dockerignore` -> `3:.env`, `4:.env.*`, `5:!.env.app.example`; `grep -c "COPY .env\|COPY \.env" backend/Dockerfile` -> `0`. Container check: `docker exec alterego-api-1 id -u` -> `10001` | |
| P11-E05 | done | `grep -n try_files frontend/nginx.conf` -> `20:    try_files $uri /index.html;` | |
| P11-E06 | done | the heading grep on README.md -> `12` | |
| P11-E07 | done | `grep -niE "openai\|gpt-4\|pinecone\|groq\|ready ?player\|not stored permanently" README.md docs/user_guide.md` -> no output | |
| P11-E08 | done | `head -1 LICENSE` -> `MIT License` | |
| P11-E09 | done | `"$PY" -I -c "import yaml; ..."` -> `['backend', 'frontend']` | |
| P11-E10 | done | `grep -c "pgvector/pgvector:pg17\|ruff check\|pytest\|run_evals\|npm run lint\|npm run build\|safety_injection_pass=1.00" .github/workflows/ci.yml` -> `7` | |
| P11-E11 | done | `grep -niE "secrets\.\|deploy" .github/workflows/ci.yml` -> no output | |
| P11-E12 | done | `cd backend && AE_APP_ENV=test AE_LLM_PROVIDER=fake AE_EMBEDDER=hash AE_STT_ENGINE=fake AE_TTS_ENGINE=fake AE_WARMUP_ON_START=false "$PY" -m pytest -q -m "not models and not live"` -> `330 passed, 25 deselected in 60.15s`, exit 0. Also `ruff check app tests evals scripts` -> `All checks passed!` | |
| P11-E13 | done | `npm run lint` exit 0; `npm run test` -> `Test Files 13 passed (13)`, `Tests 33 passed (33)`; `npm run build` exit 0 (`index-DiWwVsy2.js 170.49 kB, gzip 56.07 kB`; the P10-E13 one-liner prints `54`, under the 150 budget used in CI). Vite warns that `AvatarStage` (lazy chunk) is 1,094 kB; not the entry chunk. | |
| P11-E14 | done | G-01..G-18 run from the repo root with `$X` exactly as in README section 6 (G-12..G-14 too, legacy is gone): every one printed no output. | |
| P11-E15 | done | Stack started (see deviation): `curl -s http://127.0.0.1:8000/healthz` -> `{"status":"ok"}`; `curl -s http://127.0.0.1:3000/ \| grep -c 'id="root"'` -> `1`. Extra: nginx headers `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy: microphone=(self)`; `/wrapped` -> HTTP 200 (SPA fallback); api container `Up ... (healthy)`. | `docker compose --profile full up -d --build` built both images but failed at `Container alterego-db Creating ... Conflict. The container name "/alterego-db" is already in use` (the existing db container belongs to compose project `alterego`, this folder's project is `repo`). Not removed. Instead I ran `docker compose -p alterego --profile full up -d --build --no-deps api web`, which reuses the existing db container and its network, then stopped and removed only `alterego-api-1` and `alterego-web-1` (db and its volume untouched, still `Up (healthy)`). I also removed the empty `repo_alterego_pgdata` volume and `repo_default` network that the failed first attempt created. A fresh checkout (no pre-existing `alterego-db`) is not affected. |
| P11-E16 | done | `curl -s http://127.0.0.1:8000/readyz` -> `{"db":"ok","embedder":"ok","llm":"ok","stt":"ok","tts":"ok"}` (host Ollama reached through host.docker.internal; models mounted read-only from C:/dev/alterego/models) | |
| P11-E17 | done | README rows vs newest reports. `backend/evals/reports/2026-12-13-fake-llm.md`: `overall_pass_rate=1.00`, `safety_injection_pass=1.00`, `intent_accuracy=1.00`, `retrieval_p_at_5_mean=1.00`, `cases=25`. `backend/evals/reports/2026-12-13-llama3.2-3b.md`: `overall_pass_rate=0.96`, `safety_injection_pass=1.00`, `intent_accuracy=0.96`, `retrieval_p_at_5_mean=1.00` (failure: `night-channel-followup`, intent). README table has exactly these values. Both runs re-done in this phase (`python -m evals.run_evals --llm fake --embedder hash --report evals/reports/`; `--llm ollama --embedder fastembed --report evals/reports/`, 23 s). | The earlier real-model report file was overwritten by this run (same file name). README states the 0.92-1.00 flakiness. |
| P11-E18 | done | `grep -n "Demo video:" README.md` -> `132:Demo video: <add link>` | Placeholder; owner fills it. |

Other task cards: P11-T01 (backend Dockerfile/.dockerignore, uses `requirements.txt` because G-DEP-RM was applied in phase 06), T02 (frontend Dockerfile with plain `npm ci`, nginx.conf, .dockerignore), T03 (compose `api`/`web` under profile `full`), T04 (README and docs/user_guide.md rewrite), T05 (LICENSE), T06 (CI), T07 (eval table), T08 (sweep) all done. CI itself could not be run on GitHub (S5); verified by YAML parse and by running its commands locally. The CI bundle-budget step uses `python3` (not in the plan text: it is the same one-liner plus an assert).

## Files changed (created / modified / deleted)
Created: `backend/Dockerfile`, `backend/.dockerignore`, `frontend/Dockerfile`, `frontend/nginx.conf`, `frontend/.dockerignore`, `LICENSE`, `.github/workflows/ci.yml`, `backend/evals/reports/2026-12-13-fake-llm.md`.
Modified: `docker-compose.yml` (added `api`, `web`; `db` unchanged), `README.md` (rewritten), `docs/user_guide.md` (rewritten), `backend/evals/reports/2026-12-13-llama3.2-3b.md` (regenerated by the eval run; report files are generated output).
Deleted: none.

## Decisions made during the phase
- `.gitignore` NOT edited: phase 11 has no .gitignore task, so the orchestrator's conditional ("if the plan's .gitignore task allows") was not met. `git check-ignore docs/resume` shows it is NOT ignored and `git status` lists `docs/resume/` as untracked. I did not read, list, reference or package it. See owner actions.
- Dockerfile sets `ENV PYTHONPATH=/app`: needed because `alembic upgrade head` (the container CMD) otherwise fails with `ModuleNotFoundError: No module named 'app'` (found in the first live run, fixed, rebuilt, verified).
- Dockerfile installs from `requirements.txt` (not `requirements-app.txt`, since the legacy-removal gate was applied in phase 06). Created the user with `useradd --uid 10001` and `chown -R appuser /app`. HEALTHCHECK has interval/start-period options added.
- nginx: security headers are repeated inside `location /assets/` because `add_header` in a location block drops the server-level ones.
- README: only numbers re-measured in this phase (eval table, 25 cases) or carried from earlier reports (tag agreement 0.68 on 63 videos; real-model run flaky 0.92-1.00); no test counts quoted. Retrieval precision called "partly by construction". Piper described as optional code, not installed by default.
- CI frontend job uses `npm ci` without `--legacy-peer-deps` (the lock file installs cleanly in the Docker build too).
- Used `-p alterego` for the compose live check (see P11-E15 notes); the Quick start uses the default project name.

## Owner to-dos (demo video link, licence holder name, avatar licence)
- Add `docs/resume/` to `.gitignore` (or move it out of the repo) before any `git add`; it holds personal data and is currently untracked-but-not-ignored.
- Demo video: not done. Recording a demo and taking real screenshots needs the owner; replace `Demo video: <add link>` in README.md.
- Licence holder name in `LICENSE` ("Alter-ego contributors") may be changed.
- Avatar: README says the bundled `twin.vrm` is CC0 (per `frontend/public/avatars/LICENSE-AVATAR.txt`); update if you swap the file.
- CI has never run on GitHub (no push by rule); check the first run after pushing (pgvector service, `pip install` of the pinned requirements on ubuntu).
- Real-model eval numbers vary run to run; rerun and update the README row if you change model or prompts.

## Blockers / questions for the owner
None. Note the docker compose project-name mismatch: an `alterego-db` container created from another folder name makes `docker compose --profile full up` fail on a name conflict in this checkout; run it with `-p alterego` or recreate the db container yourself.
