# Phase 05: Frontend plumbing on the new API

## Goal

The React app talks only to the new `/v1` API: a small `fetch` client with the error envelope, a session provider (session id in `localStorage`), polling for job progress, lazy-loaded routes, and three working pages (landing/upload, processing, chat with citations, grounding chip and thumbs feedback). No WebSocket, no axios imports, no lost job IDs, explicit failure states. ESLint and Vitest work. Fixes F-01..F-08, F-15 (text part), F-34..F-36, F-39, F-41 (routes), and the frontend side of R1/R2.

## Prerequisites

- Phase 04 checker verdict has zero FAIL.
- `node --version` works; run npm from `frontend/`.

## Safety rules for this phase

S1-S11. Disk: `node_modules` lives on E:. Run `df -h /e` before `npm install`; stop if less than 300 MB free (S7). Do not uninstall npm packages (that is gate G-DEP-RM in phase 06); just stop importing them.

## Dependencies

Add (dev): `vitest`, `jsdom`, `@testing-library/react` via `npm install -D vitest jsdom @testing-library/react --legacy-peer-deps`. Keep using existing `react-dropzone`, `react-router-dom`, `lucide-react`. Remove: none (axios, recharts, html2canvas, visage stay installed until phase 06 but must not be imported by new code).

## Model needed

None for tests. LIVE checks need the new backend running (FakeLLM is fine: `AE_LLM_PROVIDER=fake AE_EMBEDDER=hash`).

---

## Task cards

### P05-T01 ESLint config (decision D15)

Create `frontend/.eslintrc.cjs`: `root: true`, `env: {browser: true, es2022: true}`, `extends: ["eslint:recommended", "plugin:react/recommended", "plugin:react/jsx-runtime", "plugin:react-hooks/recommended"]`, `plugins: ["react-refresh"]`, `parserOptions: {ecmaVersion: "latest", sourceType: "module"}`, `settings: {react: {version: "detect"}}`, `ignorePatterns: ["dist", "node_modules"]`, `rules: {"react/prop-types": "off", "react-refresh/only-export-components": ["warn", {allowConstantExport: true}]}`. Add an override for `*.test.js(x)` with `env: {node: true}` and vitest globals if used. Keep the existing `lint` script. Fix code until `npm run lint` passes with `--max-warnings 0`.

### P05-T02 Vitest

Install the dev packages above. In `vite.config.js` add `test: {environment: "jsdom", globals: true}`; remove the unused `/api` and `/ws` dev proxies; keep port 3000. Add the script `"test": "vitest run"`.

### P05-T03 API client: `frontend/src/api/client.js` and `frontend/src/api/endpoints.js`

```js
export const API_BASE_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
export class AppError extends Error { constructor({code, message, retryable, status, requestId}) }
export async function request(method, path, { json, form, signal, timeoutMs = 15000 } = {})
```

- Adds header `X-Session-Id` from `getSessionId()` (exported by `src/session/store.js`, which reads/writes `localStorage["alterego.session"]`).
- JSON bodies get `Content-Type: application/json`; `FormData` bodies do not set a content type.
- Timeout with `AbortController`; on abort throw `AppError({code: "TIMEOUT", retryable: true})`; network failure -> `code: "NETWORK"`.
- Non-2xx: parse `{"error": {...}}` into `AppError` (fallback `code: "HTTP_<status>"`); 204 returns `null`.
- JSDoc types on every exported function (decision D9).

`endpoints.js` exports: `createSession(timezone)`, `getMe()`, `deleteMe()`, `uploadFile(file)` (timeout 120000), `getJob(jobId)` (jobId passed through `encodeURIComponent`), `retryJob(jobId)`, `getProfile()`, `getStats(by)`, `sendChat(message, clientMsgId)`, `getMessages(limit = 50)`, `sendFeedback({messageId, rating, reason, comment})`, `getReady()` (`GET /readyz`).

### P05-T04 Session provider: `frontend/src/session/SessionProvider.jsx`

- On mount: if `localStorage["alterego.session"]` holds an id, `getMe()`; on `SESSION_INVALID` (401) or no id, `createSession(Intl.DateTimeFormat().resolvedOptions().timeZone)` and store the new id.
- Context value: `{sessionId, state, latestJobId, timezone, loading, error, refresh(), resetData()}` where `resetData()` calls `deleteMe()`, clears storage and creates a new session ("Delete my data").
- Hook `useSession()`.

### P05-T05 Hooks

- `src/hooks/useJob.js` `useJob(jobId)`: polls `getJob` every 1500 ms; after 60 s switches to 5000 ms; stops on `ready` or `failed`; pauses while `document.hidden` and resumes on `visibilitychange`; clears timers on unmount and when `jobId` changes; returns `{job, error}`.
- `src/hooks/useChat.js`: loads history with `getMessages()` on mount; `send(text)` creates `crypto.randomUUID()` as `client_msg_id`, appends an optimistic user bubble, appends the assistant reply, sets `sending`/`error`; a second `send` while sending is ignored (no duplicate POSTs).
- `src/hooks/useProfile.js`: `getProfile()` once; exposes `{profile, error}`.

### P05-T06 Routes: `frontend/src/App.jsx`

`React.lazy` + `Suspense` for every page: `/` `LandingPage`, `/processing` `ProcessingPage`, `/chat` `ChatPage`, `*` `NotFoundPage`. Wrap in `SessionProvider`. Guard: `/chat` requires `state === "ready"`, otherwise `<Navigate to="/processing">` when `state === "processing"` or `"failed"`, else `<Navigate to="/">`. (`/wrapped` arrives in phase 09.)

### P05-T07 Landing page: `frontend/src/pages/LandingPage.jsx`

- Short entertaining hero ("Meet the you that YouTube knows"), a one-line privacy note ("Everything stays on this computer: your file is processed locally and stored in a local database").
- Upload with `react-dropzone`: accepts `.zip` and `.json`, `maxSize` 50 MB, keyboard accessible (`getRootProps` on a focusable element plus the hidden `input`), drag-and-drop and click both work.
- After `uploadFile`: show the stats in friendly words ("Kept 151 watches of 65 videos. Skipped 2 searches, 1 ad, 2 duplicates..."), refresh the session, navigate to `/processing`.
- Error copy by code: `UNSUPPORTED_FORMAT` -> step-by-step "In Google Takeout choose JSON for YouTube history" panel; `EMPTY_HISTORY`; `TOO_LARGE`; `INVALID_UPLOAD`; `JOB_RUNNING` -> link to `/processing`; `NETWORK`/`TIMEOUT` -> "Is the backend running on 127.0.0.1:8000?". The input resets after every attempt (F-06).

### P05-T08 Processing page: `frontend/src/pages/ProcessingPage.jsx`

- `useJob(session.latestJobId)`; stage list `tagging` -> `embedding` -> `profiling` with the current one highlighted, a progress bar from `job.progress`, and `job.message`.
- While `GET /readyz` reports `"llm": "warming"`: show "Waking up the model. The first run can take about 2 minutes."
- `ready` -> navigate to `/chat`. `failed` -> failure card with `job.error.message`, a **Retry** button (`retryJob`, then resume polling) and "Upload a different file" (to `/`). Never an endless animation (F-04).

### P05-T09 Chat page: `frontend/src/pages/ChatPage.jsx` (rewrite)

- Layout: avatar area + chat panel. The avatar area renders a new `components/AvatarPlaceholder.jsx` (a styled static block with the twin's name); the real avatar arrives in phase 08. **Do not import** `components/AvatarScene.jsx` or `components/3d/Avatar.jsx` any more (they load the dead Ready Player Me URL).
- Components (new files under `src/components/chat/`): `MessageList` (`role="log"`, `aria-live="polite"`, auto-scroll unless the user scrolled up), `MessageBubble`, `GroundingChip` (labels: `strong` "Based on N videos", `weak` "Loose match", `none` "Not in your history", `exact` "From your stats"), `CitationsDrawer` (collapsed by default; titles, channel, "watched Nx"; a title links to `https://www.youtube.com/watch?v=<id>` only when the id matches `^[A-Za-z0-9_-]{11}$`, with `target="_blank" rel="noopener noreferrer"`), `FeedbackButtons` (thumbs up/down with `aria-label`, calls `sendFeedback`, disabled after voting), `SuggestedQuestions` (from `useProfile`), `Composer` (textarea, Enter to send, Shift+Enter newline, Send button with `aria-label`).
- Each message renders once (F-34). Errors from `send` show inline with the envelope message and a retry button when `retryable`.
- Voice input/output stay out of this page until phase 07 (remove the old `speechSynthesis` and recording code from ChatPage).
- A small menu with "Delete my data" (`resetData()`, confirm dialog, then navigate to `/`).

### P05-T10 Tests (Vitest)

- `src/api/client.test.js`: `parses error envelope into AppError`, `adds X-Session-Id header`, `timeout becomes TIMEOUT`, `204 returns null`.
- `src/hooks/useJob.test.jsx` (fake timers, mocked `getJob`): `polls every 1.5s`, `stops on ready`, `backs off to 5s after 60s`, `clears timers on unmount`.
- `src/components/chat/GroundingChip.test.jsx`: `renders label for each grounding`.
- `src/components/chat/CitationsDrawer.test.jsx`: `links only valid 11-char ids`.

### P05-T11 Delete the replaced files

See the Delete list. After deleting, `npm run lint`, `npm run test` and `npm run build` must pass.

### P05-T12 LIVE smoke

Backend: `cd backend && AE_LLM_PROVIDER=fake AE_EMBEDDER=hash "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000`. Frontend: `cd frontend && npm run dev -- --host 127.0.0.1`. Run P05-E15..E17. If a browser is available, do the manual flow (upload `test_data/Takeout.zip` -> processing -> chat -> ask "How many coding videos did I watch?" -> bubble with "From your stats" chip -> reload keeps history) and write what you saw; otherwise mark E18 UNVERIFIED-LIVE for the owner.

### P05-T13 Report

## Delete list

All under `frontend/src/` (replaced by the new client, hooks and pages; listed in architecture §5.1 and audit §6a "dead files"):

- `hooks/useWebSocket.js`, `hooks/useAnalysisStatus.js`, `hooks/useAvatar.js`
- `services/apiClient.js`, `services/analyzeService.js`, `services/chatService.js`, `services/uploadService.js`
- `config/api.js`, `config/constants.js`
- `components/FileUpload.jsx`, `components/InsightCard.jsx`, `components/LoadingSpinner.jsx`
- `pages/UploadPage.jsx`, `pages/AnalysisPage.jsx`, `pages/AutopsyPage.jsx`
- `components/BiasChart.jsx`, `components/DriftScore.jsx`, `components/IdentityCard.jsx` (Autopsy-only)

Keep for later phases: `hooks/useSpeech.js` (07), `utils/LipSyncController.js`, `components/AvatarScene.jsx`, `components/3d/Avatar.jsx`, `components/ErrorBoundary.jsx` (08).

## Do not touch

`backend/` (no backend change in this phase), `frontend/package.json` dependencies other than the three dev additions, `extension/`.

---

## Expected Outcome

| ID | Label | Check | Expected |
|---|---|---|---|
| P05-E01 | STATIC | `test -f frontend/.eslintrc.cjs && grep -c "react-hooks\|react-refresh" frontend/.eslintrc.cjs` | `2` or more. |
| P05-E02 | STATIC | `grep -c "\"test\": \"vitest run\"" frontend/package.json` and `grep -c "\"vitest\"\|\"jsdom\"\|\"@testing-library/react\"" frontend/package.json` | `1` and `3`. |
| P05-E03 | STATIC | `grep -n "X-Session-Id" frontend/src/api/client.js` and `grep -n "alterego.session" frontend/src/session/store.js` | One or more lines each. |
| P05-E04 | STATIC | `grep -n "127.0.0.1:8000" frontend/src/api/client.js` and `grep -rn "localhost" frontend/src` | One line; no output for `localhost`. |
| P05-E05 | STATIC | Global G-10 (WebSocket) and G-11 (axios) | No output. |
| P05-E06 | STATIC | `grep -rn "React.lazy\|lazy(" frontend/src/App.jsx` | Three or more lazy imports. |
| P05-E07 | STATIC | `grep -rn "role=\"log\"" frontend/src/components/chat` and `grep -rn "aria-live=\"polite\"" frontend/src/components/chat` | One or more lines each. |
| P05-E08 | STATIC | `grep -rn "noopener noreferrer" frontend/src/components/chat/CitationsDrawer.jsx` | One line. |
| P05-E09 | STATIC | Each path in the Delete list | Absent (`test ! -e <path>` for all 18). |
| P05-E10 | STATIC | `grep -rn "AvatarScene\|3d/Avatar\|readyplayer" frontend/src/pages frontend/src/App.jsx` | No output. |
| P05-E11 | STATIC | `grep -rn "'/ws'\|\"/ws\"\|'/api'" frontend/vite.config.js` | No output. |
| P05-E12 | TEST | `cd frontend && npm run lint` | Exit 0. |
| P05-E13 | TEST | `cd frontend && npm run test` | Exit 0; output shows the 4 test files passed. |
| P05-E14 | TEST | `cd frontend && npm run build && ls dist/assets | grep -c "^ChatPage-.*\.js$"` | Build exits 0; count `1` (chat page is a separate chunk). |
| P05-E15 | LIVE | `curl -s http://127.0.0.1:3000/ | grep -c "id=\"root\""` | `1` |
| P05-E16 | LIVE | `curl -s -i -X OPTIONS http://127.0.0.1:8000/v1/chat -H "Origin: http://127.0.0.1:3000" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type,x-session-id"` | Response headers include `access-control-allow-origin: http://127.0.0.1:3000`. |
| P05-E17 | LIVE | Same with `-H "Origin: http://evil.example"` | No `access-control-allow-origin` header. |
| P05-E18 | LIVE | Manual browser flow (P05-T12) | Written observations: upload stats shown, processing reached chat, answer bubble with "From your stats", reload kept history, failure card shown when the backend is stopped mid-poll. |

---

## Phase Report Template

Copy to `docs/coding-plan/reports/phase-05-report.md`:

```markdown
# Phase 05 report
PY=<interpreter path used>
Approvals received: <list or none>
Disk (E:) before/after npm install: <df -h /e>

| ID | Status (done/partial/not done/deviated/deferred (gate not approved)) | Evidence (command + actual output, or file:line) | Deviation notes |
|---|---|---|---|
| P05-E01 | | | |
| P05-E02 | | | |
| P05-E03 | | | |
| P05-E04 | | | |
| P05-E05 | | | |
| P05-E06 | | | |
| P05-E07 | | | |
| P05-E08 | | | |
| P05-E09 | | | |
| P05-E10 | | | |
| P05-E11 | | | |
| P05-E12 | | | |
| P05-E13 | | | |
| P05-E14 | | | |
| P05-E15 | | | |
| P05-E16 | | | |
| P05-E17 | | | |
| P05-E18 | | | |

## Files changed (created / modified / deleted)
## Decisions made during the phase
## Blockers / questions for the owner
```
