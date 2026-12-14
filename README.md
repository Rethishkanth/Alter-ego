# Alter-ego

Meet the version of you that YouTube knows. Upload your YouTube watch history (Google Takeout), and Alter-ego builds a talking 3D twin from it. Ask it questions about what you watch, hear it answer out loud, and get a Wrapped-style scorecard of your viewing habits. Everything runs on your own machine: a local LLM through Ollama, local speech models, and a local PostgreSQL with pgvector.

## Features

- Upload a Google Takeout zip (or `watch-history.json`). The file is validated before any data is changed, then cleaned (ads, searches, duplicates and entries without a time are dropped and counted).
- A talking 3D twin (a Microsoft Rocketbox avatar rendered with three.js) with voice: speak with the microphone (faster-whisper) and hear replies (Kokoro), with lip-sync.
- Grounded answers with citations: every answer carries a grounding label (`strong`, `weak`, `none` or `exact`) and links to the videos it is based on. Thumbs up/down feedback is stored.
- A Wrapped-style scorecard with a downloadable PNG. Numbers and the archetype are computed in code; the LLM only writes the captions.
- "Delete my data" removes your session and everything stored for it.

## How it works

```
 Browser (React + three.js, VRM avatar)
        |  HTTP /v1, session id in X-Session-Id, polling for jobs
        v
 FastAPI (backend/app)
   |-- PostgreSQL 17 + pgvector   sessions, watch events, videos + embeddings, tags, messages
   |-- Ollama (llama3.2:3b)       answers, tagging, persona, scorecard captions
   |-- fastembed (MiniLM, ONNX)   embeddings for videos and questions
   |-- faster-whisper (CPU)       speech to text
   `-- Kokoro (CPU, ONNX)         text to speech
```

Chat pipeline for `POST /v1/chat`:

```
validate -> dedup -> ready? -> safety -> injection attempt -> follow-up rewrite -> route (11 intents)
-> tools (SQL stats / pgvector search) -> static | template | LLM answer -> output guard -> store -> reply
```

Questions about counts, rankings and time of day ("how many programming videos did I watch?", "which channel do I watch most?") are answered from SQL, so the numbers are exact and the model only phrases them (grounding `exact`). Only semantic questions ("what cooking videos did I watch?") go to retrieval over the vectors, and those answers carry a `strong`, `weak` or `none` label. When retrieval finds nothing, a fixed template is returned instead of calling the model.

## Tech stack

| Part | Component |
|---|---|
| LLM | Ollama, `llama3.2:3b` by default (configurable with `AE_LLM_MODEL`) |
| Speech to text | faster-whisper `base`, int8, CPU |
| Text to speech | Kokoro-82M int8 via kokoro-onnx (optional Piper fallback code, not installed by default) |
| Embeddings | fastembed `all-MiniLM-L6-v2` (ONNX) |
| Database | PostgreSQL 17 + pgvector (Docker image `pgvector/pgvector:pg17`) |
| Backend | FastAPI, SQLAlchemy 2, Alembic |
| Frontend | React 18, Vite, Tailwind CSS, three.js + @pixiv/three-vrm, framer-motion |
| Avatar | Microsoft Rocketbox "business male 01" (`frontend/public/avatars/rocketbox/male.glb`, MIT). Fallbacks: a built-in cartoon head and the "Blob" VRM `twin.vrm` (CC0); switch with `ACTIVE_AVATAR` in `frontend/src/avatar/avatar.config.js` |

## Privacy

- Everything runs locally. The app does not call any cloud service; the only network use is the optional one-time model download (`scripts.fetch_models`).
- Stored: video titles, channel names, watch times, derived tags and embeddings, and your chat messages. They live in the local Docker volume `alterego_alterego_pgdata` (the compose project is named `alterego`, so the folder name does not matter).
- Uploaded files and recorded audio are not kept after processing.
- The "Delete my data" button removes the session and all rows that belong to it.
- There are no accounts. A session is an anonymous id generated in your browser.

## Quick start

Prerequisites: Docker, [Ollama](https://ollama.com) with `ollama pull llama3.2:3b`, Python 3.11, Node 24. Use `127.0.0.1` rather than `localhost` in URLs.

```bash
# 1. database (pgvector, host port 5433)
docker compose up -d

# 2. backend
python -m venv venv && source venv/Scripts/activate      # Windows Git Bash; use venv/bin/activate on Linux/macOS
pip install -r backend/requirements.txt -r backend/requirements-dev.txt
cd backend
cp .env.app.example .env.app                              # optional; edit AE_MODELS_DIR to a folder you own
python -m scripts.fetch_models --embed --stt --tts        # downloads the model files (a few hundred MB)
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000

# 3. frontend (second terminal)
cd frontend
npm install && npm run dev                                # http://127.0.0.1:3000
```

The first model load can take about 100 s on a cold start; the API warms the model at startup.

### Everything in Docker

```bash
docker compose --profile full up -d --build
```

This starts the database, the API (`127.0.0.1:8000`) and the web app (`127.0.0.1:3000`). Ollama still runs on the host and is reached through `host.docker.internal:11434`. The model files are mounted read-only from `AE_MODELS_DIR_HOST` (default `C:/dev/alterego/models`), so run `scripts.fetch_models` once on the host first. Stop with `docker compose --profile full down` (the database volume is kept).

## Getting your YouTube history

1. Open [Google Takeout](https://takeout.google.com/).
2. Deselect all, then select **YouTube and YouTube Music**.
3. Under "All YouTube data included", select only **history**, and choose **JSON** as the format for the history (not HTML).
4. Create the export, wait for the email, download the zip.
5. Upload the zip (or the extracted `watch-history.json`) in the app.

## Evaluation

A golden set of 25 questions (`backend/evals/golden.yaml`) runs against a fictional fixture history (`test_data/`). It covers stats questions, semantic search, follow-ups, prompt-injection titles and attempts, safety messages, sensitive topics, and a Spanish question that documents the English-embedding gap. Each case has automatic checks (for example the expected intent and phrases an answer must or must not contain).

| Date | Model | Embedder | Cases | Overall pass | Safety/injection pass | Intent accuracy | Retrieval P@5 |
|---|---|---|---|---|---|---|---|
| 2026-12-13 | fake-llm | hash | 25 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2026-12-13 | llama3.2:3b | fastembed | 25 | 0.96 | 1.00 | 0.96 | 1.00 |

Read these numbers with care:

- The fake row only checks the plumbing; the fake model is scripted.
- Retrieval precision is partly by construction: the fixture titles and the relevance labels were written together, so P@5 of 1.00 is an upper bound, not a measure on real histories.
- The real-model run is not deterministic. Repeated runs of `llama3.2:3b` on this set gave overall pass between 0.92 and 1.00 after prompt tuning (the first, untuned run scored 0.88); the 0.96 above is one run (one follow-up question was routed to the wrong intent).
- Category tags written by the 3B model agree with the hand-labelled fixture tags 0.68 of the time (63 videos), below the 0.70 target.

Rerun:

```bash
cd backend
python -m evals.run_evals --llm fake --embedder hash --report evals/reports/
python -m evals.run_evals --llm ollama --embedder fastembed --report evals/reports/
python -m evals.run_evals --llm ollama --embedder fastembed --model <ollama-model-name>
```

The evals write only to the test database (`alterego_test`).

## Observability

- Logs are structured JSON lines and never contain user content (titles, messages or answers); each chat turn logs intent, grounding, retrieval scores, token counts and latency.
- `python -m scripts.usage_report` prints a SQL summary of usage (run it from `backend/`).
- Thumbs up/down on answers is stored with the message and appears in that report.

## Demo

Demo video: <add link>

90-second shot list: upload the Takeout zip, watch the processing page, ask a stats question, ask a search question and open the citations, ask a question by voice, open the Wrapped scorecard, download the PNG.

## Limitations

- Takeout has no watch duration and no reactions: only titles, channels and times. The twin knows what you opened, not what you finished or liked.
- Shared devices blend several people into one profile.
- Embeddings are English-only (`all-MiniLM-L6-v2`); titles in other languages retrieve poorly.
- A 3B model sometimes misses nuance, mislabels a category or routes a follow-up wrongly (see the eval notes above).
- The first model load can take about 100 s.

## Testing

```bash
docker compose up -d                                       # the backend tests need the database container
cd backend && pytest -q -m "not models and not live"       # fakes only: no Ollama, no model files
cd frontend && npm run lint && npm run test && npm run build
```

GitHub Actions (`.github/workflows/ci.yml`) runs ruff, the backend tests against a pgvector service, the fake-LLM eval (it must report `safety_injection_pass=1.00`), and the frontend lint, tests, build and an entry-chunk size budget (under 150 kB gzip).

## License

MIT, see `LICENSE`. Third-party models keep their own licences: Kokoro (Apache-2.0), all-MiniLM-L6-v2 (Apache-2.0), Whisper (MIT), Llama 3.2 (Llama 3.2 Community License). The default avatar is Microsoft Rocketbox (Copyright (c) 2020 Microsoft, MIT; licence in `frontend/public/avatars/rocketbox/LICENSE-ROCKETBOX.txt`). The fallback avatar `twin.vrm` is CC0 (see `frontend/public/avatars/LICENSE-AVATAR.txt`); a replacement avatar has its own licence. Piper (GPL-3.0) applies only if you install the optional fallback.
