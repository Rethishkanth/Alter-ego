# Phase 08 report
PY=C:/dev/alterego/venv/Scripts/python.exe
Approvals received: G-AVATAR yes
Chosen versions: three=0.187.0 @pixiv/three-vrm=3.6.1 (reasoning: `npm view @pixiv/three-vrm version peerDependencies` -> `3.6.1`, `three: '>=0.137'`; `npm view @react-three/drei@9.122.0 peerDependencies` -> `three: '>=0.137'`, `@react-three/fiber: '^8'`, react `^18`; fiber 8.18.0 `three: '>=0.133'`; `@monogrid/gainmap-js` needs `>= 0.159.0`; `npm view three version` -> 0.187.0 (newest). All declared peers accept 0.187.0, so the newest was pinned. three-vrm 3.6.1 lists `^0.186.0` as its dev three; 0.187.0 worked in the live check.)

| ID | Status | Evidence | Deviation notes |
|---|---|---|---|
| P08-E01 | done | `grep -cE "\"@pixiv/three-vrm\": \"[0-9]"` -> `1`; `grep -cE "\"three\": \"[0-9]"` -> `1` (`"@pixiv/three-vrm": "3.6.1"`, `"three": "0.187.0"`) | |
| P08-E02 | done | `grep -oE "\"three\": \"[0-9.]+\""` -> `"three": "0.187.0"` | |
| P08-E03 | done | `npm install --save-exact three@0.187.0 @pixiv/three-vrm@3.6.1` (no `--legacy-peer-deps`, no ERESOLVE). `npm ls three` exit 0, 0 lines matching invalid/UNMET. Every dependent shows `three@0.187.0 deduped`, except `drei > stats-gl@2.4.2 > three@0.170.0`: stats-gl's own nested dependency (`three ^0.170.0`), not a peer problem. | The "one version" wording is not met literally because of that nested stats-gl copy (drei internals, unused by our code). |
| P08-E04 | done | G-15 grep `readyplayer` over `frontend/src frontend/package.json` -> no output | |
| P08-E05 | done | `grep -rn "Environment\|models\.readyplayer\|https://" frontend/src/avatar` -> no output | |
| P08-E06 | done | `AvatarModel.jsx:4` import, `:9 new VRMLoaderPlugin(parser)`, `:18 VRMUtils.deepDispose(vrm.scene)` | |
| P08-E07 | done | `grep -c ... avatar.config.js` -> `2`; `avatar.config.test.js` passes | |
| P08-E08 | done | `ls` of `AvatarScene.jsx`, `components/3d`, `utils`, `AvatarPlaceholder.jsx` -> all "No such file or directory" (`LipSyncController.js` and `3d/Avatar.jsx` deleted; empty `3d/` and `utils/` removed) | |
| P08-E09 | done | `ChatPage.jsx:14: const AvatarStage = lazy(() => import('../avatar/AvatarStage.jsx'));` | |
| P08-E10 | done | `npm run test` -> `Test Files 9 passed (9)`, `Tests 25 passed (25)`; includes `visemes.test.js (5)`, `avatar.config.test.js (1)`, `useAvatarFile.test.jsx (2)` | |
| P08-E11 | done | `npm run lint` exit 0, no warnings; `npm run build` -> `built in 5.88s` | |
| P08-E12 | done | `grep -l "VRMLoaderPlugin" dist/assets/index-*.js` -> no output | |
| P08-E13 | done | `grep -l "VRMLoaderPlugin" dist/assets/*.js` -> `dist/assets/AvatarStage-CdKmPhJS.js` (1,094 kB, gzip 289 kB; chunk-size warning only) | |
| P08-E14 | done | `LipSyncDriver.jsx:24` `if (import.meta.env.DEV) window.__alteregoLipSync = debugRef.current;` (and cleanup line 26) | |
| P08-E15 | done | Vite dev on 127.0.0.1:3000, real backend session in `ready` state. With `twin.vrm` temporarily moved aside, `/chat` page text begins "Add your avatar at frontend/public/avatars/twin.vrm" and the screenshot shows the SVG poster with that caption. File was restored afterwards. | Needed `useAvatarFile` to also treat a `text/html` HEAD response as missing, because Vite answers unknown paths with index.html and status 200. |
| P08-E16 | done | With the CC0 Blob VRM: canvas "three.js r187" rendered the avatar (screenshot shows the Blob character), no console errors. "Speak replies" on, asked "How much do I watch TechWorld with Nana?", Kokoro audio played. Sampled `window.__alteregoLipSync`: `{"lastAa":0.3357,"maxAaDuringPlayback":0.3357,"maxAaWhileSilent":0}` then `{"lastAa":0.1062,"maxAaDuringPlayback":0.4598,"maxAaWhileSilent":0}` -> 0.4598 > 0.2 and 0 < 0.05. Blink: code path only; I did not capture a blink frame, so blinking is not observed visually. | Blob is VRM 0.x (see Decisions). Blink is not visually confirmed. |

## Files changed (created / modified / deleted)
Created: `frontend/src/avatar/{avatar.config.js, visemes.js, useAvatarFile.js, AvatarModel.jsx, LipSyncDriver.jsx, AvatarPoster.jsx, AvatarStage.jsx, visemes.test.js, avatar.config.test.js, useAvatarFile.test.jsx}`, `frontend/public/avatars/twin.vrm` (copied from the owner-supplied download, 1,688,906 bytes), `frontend/public/avatars/LICENSE-AVATAR.txt` (Blob, CC0, vtubeme.com).
Modified: `frontend/package.json`, `frontend/package-lock.json` (three 0.187.0, @pixiv/three-vrm 3.6.1), `frontend/src/pages/ChatPage.jsx`, `frontend/src/components/ErrorBoundary.jsx`.
Deleted: `frontend/src/components/AvatarScene.jsx`, `frontend/src/components/3d/Avatar.jsx`, `frontend/src/components/AvatarPlaceholder.jsx`, `frontend/src/utils/LipSyncController.js`.
Not touched: `backend/`, `frontend/src/api/`, `frontend/src/hooks/useAudioPlayer.js` (no export needed). No commit made. Global greps G-01..G-11, G-12..G-15 (all with `$X`) produced no output.

## Decisions made during the phase
- The owner's avatar is VRM 0.x, but the plan assumed 1.0. `VRMLoaderPlugin` converts the 0.x presets to the 1.0 names (`a,i,u,e,o` -> `aa,ih,ou,ee,oh`; `blink_l/r` -> `blinkLeft/blinkRight`), so `visemeMap` is unchanged. `VRMUtils.rotateVRM0` runs for every file and does nothing for 1.0.
- Blob has only a combined `blink` preset, so `setBlink` falls back to `blink` when `blinkLeft/blinkRight` do not exist.
- `framing.face` changed from the plan's `pos [0,1.45,0.75] target [0,1.4,0]` to `pos [0,1.45,1.7] target [0,1.35,0]`: the plan's value showed only a huge face crop on this model. `body` is untouched. Camera fov is 30.
- `maxAaWhileSilent` is only updated once 30 frames have passed since playback ended, so the mouth's release ramp is not counted as speech. A first live run without that rule showed 0.65 purely from the ramp.
- `ErrorBoundary` got a `fallback` prop (used by `AvatarStage`) and friendly default text.
- `AvatarStage` takes `player` (`analyser`, `playing`, `source`) plus an optional `caption`, and shows the poster with "Loading avatar..." while the HEAD check runs.
- Dependency choice: `three` 0.187.0 (newest, accepted by all peers). The three-vrm chunk is 1.09 MB (gzip 289 kB) and lazy.
- Live check used a throwaway session on the new app (127.0.0.1:8000, Docker DB 5433), uploaded `test_data/Takeout.zip`, then deleted the session (`DELETE /v1/sessions/me` -> 204). Vite and uvicorn started by me were stopped.

## Blockers / questions for the owner
- None. Open points: blink not visually captured; `npm ls three` shows stats-gl's private three 0.170.0 (transitive); `npm audit` reports 30 vulnerabilities in existing dependencies (not addressed, out of scope).
