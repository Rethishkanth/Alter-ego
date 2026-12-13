# Alter-ego audit report

Date: 2026-12-13. Scope: backend, frontend, Chrome extension, repo hygiene, dependencies.
Method: five read-only sub-agents (Sonnet, medium effort) plus live tests run by the lead session.
No project code was changed and nothing was deleted. The only side effects: a JSON backup of the old database at `E:\Projects\alterego-db-backup\` (outside the repo), `test_data/`, and this file.

**Evidence labels used below**
- **LIVE** = reproduced by running the app.
- **CODE** = confirmed by reading the code (by the lead or a sub-agent).
- **UNVERIFIED** = needs API keys, or the claim could not be reproduced.

---

## 1. Headline

The project is a working prototype with a sound folder structure and weak internals. Around 120 findings were reported (some overlap). They reduce to eight root causes:

| # | Root cause | What it breaks |
|---|---|---|
| R1 | **No isolation / no ownership.** One global tenant: every table, the Pinecone index and the WebSocket are shared. The frontend also loses the job ID, so "latest job" is the normal path. | Two users destroy each other's data; a public deploy is unsafe. |
| R2 | **Failures reported as success.** LLM error text is stored as real results; Pinecone failure is silent; clustering failure becomes an LLM hallucination; an empty upload wipes data and returns success. | Wrong or empty avatar with a "completed" job. |
| R3 | **Weak retrieval** (Part A/C of the RAG audit: no threshold, no filters, title-only vectors, no query rewriting, no memory). | Evidence cited by the avatar is often irrelevant. |
| R4 | **No path for aggregate questions** ("my interests", "how much at night"). | RAG cannot answer the questions users will actually ask. |
| R5 | **Voice is disconnected.** The frontend hardcodes browser speech; backend TTS is generated and thrown away; F5-TTS is not even installed. | The robotic voice. |
| R6 | **Security gaps:** SSRF proxy, unrestricted uploads, leaked error text, a credential in git history, open WebSocket and CORS config. | Unsafe to expose publicly. |
| R7 | **Not deployable as-is:** about 1.6 GB venv, torch, Whisper and F5 in the API process, cwd-relative paths, no pool pre-ping, ephemeral disk, hardcoded localhost URLs. | Cannot run on a free tier. |
| R8 | **Hygiene and docs:** README describes a different stack (OpenAI, GPT-4, Web Speech); extension is dead code with fake icons; no tests, CI, LICENSE. | Looks unfinished to a reviewer. |

---

## 2. Verified live by the lead session

| Test | Result | Finding |
|---|---|---|
| Upload valid `Takeout.zip` (158 entries) | 154 stored, 2 duplicates skipped, 2 invalid dropped | Parsing and dedup work. **LIVE** |
| Upload the same file again | Same result; all data was wiped and rebuilt first | Upload is destructive by design. **LIVE** |
| Upload a non-zip | 400 "Only .zip files are supported" | Works. **LIVE** |
| Upload an **empty zip** | HTTP 200 "success", 0 posts, existing data already wiped | Wipe runs before validation (B-21, B-20). **LIVE** |
| Stored rows after upload | Search entries, ads, removed videos, an empty title and 2 prompt-injection titles were all kept as "videos"; one video ID kept `&t=120s` | Parser filters almost nothing (B-31). **LIVE** |
| `/ask` with an unknown job ID | 200, avatar "says" `Analysis unavailable: Groq API Key missing.`; `confidence: 1.0` | Error text becomes speech; job ID not validated. **LIVE** |
| `/ask` with `mode: "banana"` | Accepted silently | No input validation. **LIVE** |
| `/proxy_audio?url=http://localhost:8000/health` | Returned the internal response as `audio/wav` | **SSRF confirmed.** **LIVE** |
| `/proxy_audio?url=http://169.254.169.254/...` | HTTP 200 with an empty body, then an unhandled exception in the server log | Errors surface after 200 headers are sent. **LIVE** |
| CORS preflight from a foreign origin | No allow-origin header | CORS correctly blocks foreign origins. **LIVE** |
| Run analysis without keys | Job ended "completed" in 4-7 s; `behavioral_summary` and `avatar_persona` both stored as the literal text "Analysis unavailable: Groq API Key missing."; Pinecone upsert skipped with only a log warning | **Fake success confirmed.** **LIVE** |
| Does analysis freeze the server? | 236 health checks during analysis runs: worst latency 0.03 s | **Not reproduced** at 154 posts (see section 7). **LIVE** |
| Extension icons | All three are 13-byte text files containing "placeholder" | Extension cannot load. **LIVE** |
| Repo | `mock_data/watch-history.json` tracked; `alter_ego.db` was committed (still in history); a password-like string sits in a comment in `create_db_script.py` (tracked) | Hygiene/secret finding. **LIVE** |
| `frontend` | No ESLint config exists, so `npm run lint` cannot work | **LIVE** |

---

## 3. Backend findings (42 reported, by priority)

Source: sub-agent code audit (CODE), with items marked LIVE verified by the lead.

### Critical / High
- **B-01 No auth or tenancy anywhere.** Any visitor can read the latest profile, wipe all data, or burn Groq quota. (R1)
- **B-02 SSRF in `/proxy_audio`**: no allowlist, redirects followed, no timeout, body streamed back. **LIVE** (R6)
- **B-10 Blocking sync calls inside `async def` routes** (`/ask`, upload, analysis pipeline, autopsy). By the code this should freeze the event loop; **not reproduced live** at small scale, so treat as unverified until tested with real Groq latency.
- **B-13 No `db.rollback()` after a failed commit**, so jobs can stay `in_progress` forever; no recovery of stale jobs after a restart.
- **B-16 LLM error strings stored as results**, job marked completed. **LIVE**
- **B-17 Clustering failure returns `{}` and the LLM is asked to analyze nothing.** CODE
- **B-24 Retrieval and conversations not scoped to a job or user**; Pinecone index name hardcoded, so dev and prod share it. CODE
- **B-32 N+1 queries and a commit per row on upload** (about 150k round-trips for 50k entries). CODE
- **B-35 DB engine not cloud-ready**: no `pool_pre_ping`/`pool_recycle`; a `postgres://` URL fails on SQLAlchemy 2.x. CODE
- **B-36 Memory footprint and boot coupling**: one process loads torch, MiniLM, DistilBERT, Whisper and F5; `voice_service` imports Whisper at module top, so a failed import crashes the whole API including `/health`. CODE

### Medium
- B-03 proxy turns its own 400 into a 500 and leaks detail.
- B-04 client filenames used in temp paths (path traversal on Windows hosts).
- B-05 no upload size limit, no zip-bomb limit, case-sensitive `.zip` check; `/voice` reads the whole body.
- B-06 `str(exc)` returned to clients in many places; 500s lose CORS headers, so the browser shows a CORS error.
- B-07 password-like string in a tracked comment in `create_db_script.py`; hand-rolled URL parsing breaks on passwords containing `@`. **Verified present; rotate it if it was ever reused.**
- B-11 lazy model loads are not thread-safe; shared models called concurrently.
- B-12 failed F5-TTS load is retried on every request.
- B-14 background task reuses the request-scoped DB session.
- B-15 no guard against concurrent uploads/analyses; `/analyze` spawns a new job per click.
- B-18/B-19 embedding failure returns an empty array; sentiment failure returns all-NEUTRAL stored as real data.
- B-20 upload with no usable data reports success (Takeout defaults to HTML, so many users will hit this).
- B-21 the wipe happens before the upload is validated. **LIVE**
- B-23 fabricated fallback replies are saved to `conversations` and later "psychoanalysed" by the autopsy.
- B-25 regenerated autopsy returns the stale report (`.first()` without ordering).
- B-26 autopsy stores unvalidated LLM JSON and returns fake "The Unknown/The Glitch" reports with HTTP 200.
- B-27 `get_all_posts(limit=10000)` silently truncates large histories.
- B-37 `requirements.txt` incomplete and unpinned: `sentence-transformers` and `requests` are only present by accident; `f5-tts` not installed.
- B-38 cwd-relative paths, never-deleted audio files, `BACKEND_URL` default `http://localhost:8000`.

### Low
B-08 open WebSocket with broadcast to all; B-09 CORS list and public `/docs`; B-22 TTS failure returns `""`; B-28 topics store list positions, not post IDs; B-29 wipe does not clear tables that reference `posts`; B-30 persona sent twice, history stored but never sent to the LLM; B-31 parser edge cases; B-33 repeated work (TF-IDF refit, no batch size); B-34 unbounded question/TTS text, `mode` unvalidated; B-39 import-time side effects (Pinecone calls, log directory), deprecated `on_event`, no migrations; B-40 Windows-only ffmpeg path, wrong F5 reference transcript; B-41 dead code; B-42 "tests" are manual scripts that break collection.

---

## 4. Frontend findings (45 reported)

Build: succeeds; one **1.7 MB (477 kB gzip) bundle**, no code splitting; `three-mesh-bvh` warning from a three/drei version mismatch. `npm audit`: 30 vulnerabilities (1 critical, 15 high); most are build-time, but `axios` advisories reach the shipped bundle.

### High
- **F-01 jobId lost between routes** (hook state, not shared). **CODE**
- **F-02 every page opens its own WebSocket**; **F-03 reconnect loop continues after unmount**, no backoff.
- **F-04 AnalysisPage has no failure path**: if analysis fails or the request throws, the UI animates forever.
- **F-15 recordings silently dropped** if the user finishes while a response is loading (effect depends only on `audioBlob`).
- **F-22 `useWebSpeech` is `useState(true)` and never changed**: backend audio is never played, lip-sync via real audio never runs, and `/proxy_audio` is unused. (Confirmed by the lead and a sub-agent.)
- **F-23 voice flow gaps**: `speakText(undefined)` would say "undefined"; no timeout; errors set state that is never rendered.
- **F-24 microphone stream leaks** on navigation, recorder error and double-click.
- **F-29/F-30 avatar model URLs hardcoded** to third-party Ready Player Me CDN links in two files; cached GLBs never disposed. Ready Player Me service status should be checked before relying on it (UNVERIFIED).
- **F-33 devil-mode leftovers** across `ChatPage.jsx` and `chatService.js` (state, toggle, second avatar, pitch/rate, red styling, animation, request field).
- **F-41 no code splitting**; **F-44 ChatPage unusable on mobile** (`w-1/2` split, `h-screen`, global `overflow-hidden`); **F-45 poor keyboard and screen-reader access** (upload target is a non-focusable div, icon buttons without labels, no `aria-live`, no reduced-motion handling).

### Medium
F-05 duplicate analysis start race; F-06 upload ignores `success:false`, no input reset; F-07 drop zone has no drop handler, `MAX_FILE_SIZE` unused, 60 s timeout will abort large uploads; F-08 Autopsy bypasses `apiClient`, double POST under StrictMode (two LLM calls); F-16 stale label in `toggleMode`; F-17 avatar audio effect re-runs on every parent render; F-18 `useAvatar.js` is dead; F-25 MIME type/extension mismatch on Safari; F-26 recording has no limits or feedback; F-27 lip-sync controller races and leaks; F-31 morph lookups brittle and the head mesh match is wrong; F-32 Canvas performance and CDN dependencies; F-34 system messages render twice; F-35 `ChatWindow` misused, no auto-scroll; F-36 missing empty/error/loading states; F-38 inline `<style>` blocks block a strict CSP; F-39 unencoded `jobId` in URLs, hardcoded `localhost` API/WS fallbacks (mixed content on HTTPS), third-party image hosts; F-42 unused dependencies; F-43 costly CSS effects, undefined `animate-noise`.

### Low
F-09..F-14 (fake timestamp, flickering card ID, no error handling on card export, chart data-shape assumptions, double border, typo), F-19..F-21, F-28, F-37 (fake progress), F-40 (console logging).

---

## 5. Extension and repo findings (34 reported)

- **The extension is dead code.** It stores video metadata and liked tweets in `chrome.storage` and offers a JSON download; nothing in the frontend or backend can consume it (the upload route is zip-only). Its manifest says "Transcribes YouTube videos" but nothing transcribes. Permissions are broader than needed; icons are fake. **LIVE**
- **README is wrong about the stack**: claims OpenAI/GPT-4, `OPENAI_API_KEY`, Web Speech API STT, a `frontend/.env.example` that does not exist, "not stored permanently" (data is stored in Postgres and Pinecone), and MIT licence with no LICENSE file.
- **Hygiene:** committed `alter_ego.db` in git history (contents not inspected); tracked sample `watch-history.json` contradicts `.gitignore`; `test_data/generate_test_history.py` would be silently ignored by `git add`; stray duplicate setup scripts; no tests, CI, Docker or LICENSE; unpinned requirements; machine-specific `E:\` paths in docs; commit history includes a zip-download artifact folder.

---

## 6. Dependencies

### 6a. NOT NECESSARY (for your review — nothing has been deleted)

**Backend (Python)**

| Package | Evidence | Notes before removing |
|---|---|---|
| `bertopic` | No import anywhere; `clustering.py` says it replaced BERTopic with KMeans + TF-IDF | **Only package keeping `sentence-transformers` installed.** Declare `sentence-transformers` (or replace it) in the same change. Also pulls in `umap-learn`, `hdbscan`, `plotly`, `pandas`, `pynndescent` (roughly 150-300 MB). |
| `nltk` | No import, no data download, nothing requires it | Safe. |
| `replicate` | No import, nothing requires it | Safe. Left over from an earlier cloud TTS path. |

Not removable although they look unused: `python-multipart` (needed for uploads) and `websockets` (needed by uvicorn for WebSocket).

**Frontend (JavaScript)**

| Package | Evidence | Notes |
|---|---|---|
| `@readyplayerme/visage` | Zero imports; also causes missing peer dependencies | Safe. |
| `clsx` | Zero imports | Safe. |
| `tailwind-merge` | Zero imports | Safe. |
| `framer-motion` | Zero imports | **Your call**: keep if you want Wrapped-style slide animations (it fits that use well). |
| `@types/react`, `@types/react-dom` | Pure JS project | Safe. |
| `eslint`, `eslint-plugin-react`, `eslint-plugin-react-hooks`, `eslint-plugin-react-refresh` | No ESLint config exists, so lint cannot run | Remove, or add a config (better). |
| `react-dropzone` | Only used by `FileUpload.jsx`, which nothing imports | Remove, or use it in the upload page (which currently has no drop handler). |

Dead files found along the way: `hooks/useAvatar.js`, `components/FileUpload.jsx`, `components/InsightCard.jsx`, `components/LoadingSpinner.jsx`, most of `config/constants.js`.

**The peer-dependency conflict**: `three@0.158` is pinned, but drei's `@monogrid/gainmap-js` needs `three >= 0.159`; `visage` additionally has missing peers. Removing `visage` and bumping `three` should let a plain `npm install` work without `--legacy-peer-deps`. (UNVERIFIED which of the two triggered the original error.)

### 6b. Needed, with deployment-friendlier alternatives
Sizes and RAM figures below are **from memory, unverified** (sub-agent web research was unavailable). Measured today: venv 1.6 GB, torch 554 MB.

| Current | Used for | Recommended | Fallback | Effort |
|---|---|---|---|---|
| `torch` (CPU) | Pulled in by transformers, sentence-transformers, Whisper, local TTS | Remove from the deploy by replacing the four uses below | Keep only in a separate worker | Medium (sum of below) |
| `transformers` (SST-2 sentiment) | Binary sentiment on titles | LLM batch mood tagging with Groq (also fits the scorecard) | ONNX int8 build with `onnxruntime` | Low / Medium |
| `sentence-transformers` | MiniLM embeddings (384-d) | `fastembed` (ONNX, same model, same 384 dimensions) | Hosted embedding API | Low |
| `openai-whisper` | Speech to text | Groq-hosted Whisper | `faster-whisper` int8 | Low |
| `pinecone` | Vector search | `pgvector` in the existing Postgres (Neon and Supabase support it) | Keep Pinecone | Medium |
| F5-TTS + `soundfile` | Voice (not installed) | Kokoro (ONNX, local) or Piper; `edge-tts` is easiest but sends text to Microsoft | Hosted TTS API | Low to Medium |
| `psycopg2-binary` | Postgres driver | Keep (set the `postgresql+psycopg2://` scheme explicitly) | `psycopg` v3 | None |
| `scikit-learn` | KMeans, TF-IDF | Keep | n/a | None |
| `groq` | LLM | Keep, and extend to STT and mood tagging | n/a | None |

Frontend: keep `three`, fiber, drei (the 3D avatar is the core feature) but **lazy-load** the chat page and the Autopsy page, and dynamically import `html2canvas` on click. `recharts` (one radar chart) could become a small SVG component. `axios`, `react-dropzone`, `lucide-react`, `react-router-dom` are fine.

Estimated install: now about 1.3-1.6 GB; after zero-risk cleanup about 1.0 GB; after the recommended swaps about 250-350 MB (UNVERIFIED estimate).

---

## 7. Not verified / needs follow-up

- **Anything involving Groq** (real replies, persona quality, autopsy scores, mood tagging quality) needs a Groq key.
- **Anything involving Pinecone retrieval** (threshold behaviour, retrieval quality). Not needed if we move to pgvector first.
- **Event-loop blocking (B-10):** code says analysis and chat run blocking calls on the loop, but a live test at 154 posts did not show stalls. Re-test with real Groq latency and a large history before treating it as a defect.
- **Hosted TTS/STT claims, Ready Player Me longevity, fastembed vector parity, library sizes:** from memory.
- `alter_ego.db` in git history: contents not inspected.
- Frontend runtime behaviour (the audit was static plus a build). The avatar's morph targets were not run.

---

## 8. Suggested fix order (backend and frontend first, as requested)

1. **Safety net:** per-job isolation, validate-before-wipe, fail loudly instead of faking success, remove SSRF proxy, upload limits, generic error messages. (R1, R2, R6)
2. **Retrieval:** pgvector, relevance threshold, metadata filters, per-job scoping, conversation memory, stats path for aggregate questions. (R3, R4)
3. **Frontend plumbing:** one WebSocket provider, persisted job ID, failure states, mic cleanup, remove devil mode. (R1, R5)
4. **Voice:** wire real audio, new TTS, hosted STT. (R5)
5. **Dependencies:** apply the approved removals and swaps. (R7)
6. Then UI/UX and the Wrapped-style scorecard, then deployment.
