# Phase 05 report
PY=C:/dev/alterego/venv/Scripts/python.exe
Approvals received: G-ENV, G-DL-EMBED
Disk (E:) before/after npm install: before `E: 20G 20G 443M 98%`, after install `406M`, after build/tests `431M` (all above the 300 MB floor).

| ID | Status | Evidence | Deviation notes |
|---|---|---|---|
| P05-E01 | done | `test -f frontend/.eslintrc.cjs && grep -c "react-hooks\|react-refresh" frontend/.eslintrc.cjs` -> `3` | |
| P05-E02 | done | `grep -c "\"test\": \"vitest run\"" frontend/package.json` -> `1`; `grep -c "\"vitest\"\|\"jsdom\"\|\"@testing-library/react\"" frontend/package.json` -> `3` | Also installed `@testing-library/dom` (required peer of RTL 16; `--legacy-peer-deps` does not auto-install it) and pinned `vitest@^2.1.9` (installed vite is 5.4.21; vitest 3/4 want newer vite). |
| P05-E03 | done | `frontend/src/api/client.js:30: if (sessionId) headers['X-Session-Id'] = sessionId;` ; `frontend/src/session/store.js:1: const KEY = 'alterego.session';` | |
| P05-E04 | done | `frontend/src/api/client.js:3: export const API_BASE_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000';` ; `grep -rn "localhost" frontend/src` -> no output (rc=1) | |
| P05-E05 | done | G-10 `grep -rnI $X "WebSocket\|WS_URL\|useWebSocket" frontend/src` -> no output; G-11 axios grep -> no output | |
| P05-E06 | done | `frontend/src/App.jsx:6-9`: four `lazy(() => import(...))` (LandingPage, ProcessingPage, ChatPage, NotFoundPage) | |
| P05-E07 | done | `frontend/src/components/chat/MessageList.jsx:23: role="log"` and `:24: aria-live="polite"` | |
| P05-E08 | done | `frontend/src/components/chat/CitationsDrawer.jsx:26: rel="noopener noreferrer"` | |
| P05-E09 | done | Loop `test ! -e frontend/src/<path>` over the 18 Delete-list paths -> `absent=18`. Empty dirs `config/` and `services/` also removed with `rmdir`. | |
| P05-E10 | done | `grep -rn "AvatarScene\|3d/Avatar\|readyplayer" frontend/src/pages frontend/src/App.jsx` -> no output | |
| P05-E11 | done | `grep -rn "'/ws'\|\"/ws\"\|'/api'" frontend/vite.config.js` -> no output | |
| P05-E12 | done | `cd frontend && npm run lint` -> exit 0 (`lint_exit=0`) | Needed code fixes in kept legacy files, see Decisions. |
| P05-E13 | done | `npm run test` -> `Test Files 4 passed (4)`, `Tests 10 passed (10)` (client.test.js 4, useJob.test.jsx 4, GroundingChip.test.jsx 1, CitationsDrawer.test.jsx 1) | |
| P05-E14 | done | `npm run build` -> `built in 4.86s`; `ls dist/assets \| grep -c "^ChatPage-.*\.js$"` -> `1` (`ChatPage-DmvsY4kO.js 8.36 kB`) | |
| P05-E15 | done | `curl -s http://127.0.0.1:3000/ \| grep -c "id=\"root\""` -> `1` | |
| P05-E16 | done | OPTIONS with `Origin: http://127.0.0.1:3000` -> `HTTP/1.1 200 OK`, `access-control-allow-origin: http://127.0.0.1:3000`, `access-control-allow-headers: Accept, Accept-Language, Content-Language, Content-Type, X-Session-Id` | |
| P05-E17 | done | OPTIONS with `Origin: http://evil.example` -> `HTTP/1.1 400 Bad Request`, body `Disallowed CORS origin`, no `access-control-allow-origin` header | |
| P05-E18 | partial | Real browser (built-in Browser pane) against vite on 127.0.0.1:3000 and backend (`AE_LLM_PROVIDER=fake AE_EMBEDDER=hash`) on 127.0.0.1:8000. Observed: (1) landing page renders hero and privacy note; session auto-created in localStorage. (2) Dropping a file with `[]` through the dropzone input showed "We found no watched videos in that file..." (EMPTY_HISTORY). (3) The real `Takeout.zip` upload could not be driven through the file picker from this pane, so it was POSTed with curl using the UI's session id (stats returned: 158 seen, 151 kept, 65 videos, dropped ad 1/no_time 1/duplicate 2/empty_title 1/not_a_watch 2); the on-page "Kept N watches" summary text after a UI upload was therefore not seen. (4) First session used the browser timezone `Asia/Calcutta`: the job FAILED (backend bug, see blockers), the UI redirected `/chat` -> `/processing` and showed the failure card "Something went wrong while analysing your history. Please retry." with Retry and "Upload a different file"; Retry resumed polling and failed again. (5) With a UTC session, `/chat` loaded (state ready), showed catchphrase and 5 suggested questions; asked "How many coding videos did I watch?" -> bubble "The number is 39." with chip "From your stats" and "Show sources (1)"; thumbs-up clicked; page reload kept the history. (6) Backend killed, sent "hello again": inline alert "Could not reach the backend." with Retry button. The processing->chat auto-navigation was not observed (job finished before the page loaded). | Smoke sessions deleted (DELETE /v1/sessions/me 204, then 401 on /me). Only processes I started were stopped. |

## Files changed (created / modified / deleted)
Created (frontend/): `.eslintrc.cjs`; `src/api/client.js`, `src/api/endpoints.js`, `src/api/client.test.js`; `src/session/store.js`, `context.js`, `useSession.js`, `SessionProvider.jsx`; `src/hooks/useJob.js`, `useChat.js`, `useProfile.js`, `useJob.test.jsx`; `src/components/AvatarPlaceholder.jsx`; `src/components/chat/{MessageList,MessageBubble,GroundingChip,CitationsDrawer,FeedbackButtons,SuggestedQuestions,Composer}.jsx`, `GroundingChip.test.jsx`, `CitationsDrawer.test.jsx`; `src/pages/{LandingPage,ProcessingPage,NotFoundPage}.jsx`.
Modified: `package.json` (+test script, +vitest, jsdom, @testing-library/react, @testing-library/dom as devDependencies), `package-lock.json`, `vite.config.js` (test block, proxies removed, `__dirname` replaced by `fileURLToPath(new URL(...))` for lint), `src/App.jsx`, `src/pages/ChatPage.jsx` (rewritten), `src/utils/LipSyncController.js` (import of `API_BASE_URL` now from `../api/client`; unused `THREE` import removed), `src/components/3d/Avatar.jsx` (unused `React` import and unused `framing` prop removed), `src/components/AvatarScene.jsx` (unused React/useThree/camera/vec removed), `src/components/ChatWindow.jsx` (unused React import removed).
Deleted: the 18 Delete-list files (`hooks/useWebSocket.js`, `useAnalysisStatus.js`, `useAvatar.js`; `services/apiClient.js`, `analyzeService.js`, `chatService.js`, `uploadService.js`; `config/api.js`, `constants.js`; `components/FileUpload.jsx`, `InsightCard.jsx`, `LoadingSpinner.jsx`, `BiasChart.jsx`, `DriftScore.jsx`, `IdentityCard.jsx`; `pages/UploadPage.jsx`, `AnalysisPage.jsx`, `AutopsyPage.jsx`) plus the now-empty `src/config/` and `src/services/` directories.
No backend files touched.

## Decisions made during the phase
- vitest pinned to `^2.1.9` (vite 5 compatible); `@testing-library/dom` added as the RTL peer. Both are devDependencies only, no runtime dependency change.
- `src/utils/LipSyncController.js` (kept for phase 08) imported the deleted `config/api.js`; I redirected the import to `../api/client` (same `API_BASE_URL` name) rather than leave a dangling import. Same file also lost an unused `THREE` import so lint passes.
- Lint fixes in kept legacy 3D files were minimal (unused imports/vars). For react-three-fiber props I added `'react/no-unknown-property': ['error', {ignore: ['position','intensity','dispose','object']}]` to `.eslintrc.cjs` instead of editing the 3D JSX.
- `components/ChatWindow.jsx` is not on the Delete list but is now unused (the old ChatPage was its only importer). Left in place (only an unused-import fix); the owner or a later phase may delete it.
- Session context split into `session/context.js` + `session/useSession.js` + `SessionProvider.jsx` so files export only components (react-refresh rule, `--max-warnings 0`). `useSession()` is still the hook. StrictMode double-mount is handled by sharing one in-flight bootstrap promise (no second session created).
- `useJob` also returns `restart()` (used by Retry to resume polling). `sendChat` uses a 120 s timeout (cold model); the plan gave no value.
- Client-side rejection from react-dropzone maps to `TOO_LARGE` (file-too-large) or `UNSUPPORTED_FORMAT` with the same copy panels as server errors.
- `/chat` guard renders the page inside a `ChatGuard` element (loading state while the session loads).
- On chat send failure the optimistic user bubble is removed and Retry re-sends the stored text with a fresh `client_msg_id`.
- Global greps G-01..G-09 (from phase 05 or lower) and G-10/G-11 all produced no output.

## Blockers / questions for the owner
- Backend bug found by the LIVE smoke (not fixed; backend is out of scope for phase 05): the browser reports timezone `Asia/Calcutta` (a legacy alias). `POST /v1/sessions` accepts it (Python zoneinfo knows it) but the pgvector Postgres image rejects it at job time: `psycopg.errors.InvalidParameterValue: time zone "Asia/Calcutta" not recognized` in the `profiling` stage, so the job fails with INTERNAL on every retry. Fix in a backend phase: validate timezone names against Postgres (`pg_timezone_names`) or canonicalise aliases (`Asia/Calcutta` -> `Asia/Kolkata`) in `SessionCreate`. Until then, this owner's real browser session will fail analysis.
- E18 is partial: the real file-picker upload of `Takeout.zip` through the UI was not driven (pane cannot supply a local file), and the processing->chat auto-redirect was not witnessed. The owner should do one manual upload.
- Orphan files for later cleanup: `components/ChatWindow.jsx` (unused).
- A second vite dev server (pid 4432, bound on [::1]:3000, not started by me) was already running and was left alone.
