# Rocketbox wiring: independent check

Checked against `docs/coding-plan/reports/rocketbox-wiring-report.md`. The implementer's claims were treated as unverified and re-tested. Nothing was fixed, committed or added to git. Servers were not started or stopped. Legacy `/upload` and `/analyze` were not called. No `.env` or `docs/resume/` files were read.

Totals: **PASS 17, FAIL 0, UNVERIFIED 3.**

## 1. Lint, tests, build

| # | Item | Result | Evidence |
|---|------|--------|----------|
| 1a | `npm run lint` has 0 warnings | PASS | Exit code 0. The script runs with `--max-warnings 0`. |
| 1b | `npm test` all pass | PASS | 21 files, 118 tests passed, 0 failed. Includes `rocketbox/lipsync.test.js` (12) and `rocketbox/pose.test.js` (4). |
| 1c | `npm run build` OK | PASS | Exit code 0. Log at `C:/dev/alterego/tools-scratch/build-check.log`. |
| 1d | Entry chunk about 56 kB gzip | PASS | `index-CbXWU43z.js` 170.80 kB, **56.20 kB gzip**. |
| 1e | GLTF and meshopt code in lazy chunks | PASS | `RocketboxScene-D3FVloJl.js` 34.32 kB (10.68 gzip) and `GLTFLoader-DZfl71zs.js` 47.03 kB (14.01 gzip). "meshopt" appears only in these two chunks, not in the entry. |

Note: the build warns that `AvatarStage` is 907.75 kB (245.35 kB gzip). This is the three.js and r3f chunk, which the report says was already there before this change.

## 2. Static review

| # | Item | Result | Evidence |
|---|------|--------|----------|
| 2a | `ACTIVE_AVATAR` is `'rocketbox'` | PASS | `frontend/src/avatar/avatar.config.js:66`. |
| 2b | `toon` and `twin` still selectable | PASS | Both are in `AVATARS`. `AvatarStage.jsx` branches on `format`: `procedural` (toon) and the VRM path via `AvatarModel`. Config tests cover both. The `twin` render itself was not checked visually. |
| 2c | Frustum culling disabled on avatar meshes | PASS | `RocketboxAvatar.jsx`: `obj.frustumCulled = false` for every mesh in the clone. |
| 2d | Morph targets on every mesh piece | PASS | `male.glb` has 1 mesh with 11 primitives. Every primitive has 67 targets, and all of these are present: the 7 visemes, `eyeBlinkLeft/Right`, `browInnerUp`, and the 8 `eyeLook*` morphs. The code writes morphs to every mesh that has a morph dictionary. |
| 2e | Lip-sync closes after silence | PASS | `lipsync.test.js` "closes completely within the close time after speech stops" passes. The envelope gate and weight snap are in `lipsync.js`. Unit test only, not timed in a browser. |
| 2f | Reduced-motion handling present | PASS | `prefersReducedMotion()` via `matchMedia`. When set, `calm` disables gaze, `browPose`, `idlePose` and `speakingNod`. Blink and mouth keep working. |
| 2g | Dev routes gated by `import.meta.env.DEV`, absent from `dist` | PASS | `App.jsx:13-14` sets both dev pages to `null` outside DEV. `window.__rocketboxMorphs` and `__rocketboxFrames` are gated in `RocketboxAvatar.jsx`. `LipSyncDriver.jsx:26` gates `window.__alteregoLipSync`. In `dist/`, grep finds no `/dev/avatar`, `/dev/rocketbox`, `AvatarDevPage`, `RocketboxDevPage`, `__rocketboxMorphs`, `__rocketboxFrames` or `__alteregoLipSync`. |
| 2h | LICENSE and NOTICE exist | PASS | `frontend/public/avatars/rocketbox/LICENSE-ROCKETBOX.txt` is the full MIT text, Copyright (c) 2020 Microsoft. `NOTICE.txt` is also present. |
| 2i | README credits Microsoft Rocketbox (MIT) | PASS | `README.md` line 47 (avatar row) and line 156 (licence paragraph) name Microsoft Rocketbox, MIT, and the licence path. |
| 2j | Reduced motion works at runtime | UNVERIFIED | Only the code path was checked. It was not exercised in a browser. |

Observation: `dist/avatars/rocketbox/` ships `female.glb` (821 kB), which nothing uses. The report says so. This is not a failure, but it adds to the download.

## 3. Visual review (`C:\dev\alterego\live\rocketbox-chat-*.png`)

I viewed 6 of the 14 screenshots: desktop idle, desktop speech1, desktop speech3, phone360 idle, phone360 speech1 and dev-aa. The rest were not viewed.

| # | Item | Result | Notes |
|---|------|--------|-------|
| 3a | Framed cleanly, no spread arms, face visible | PASS | Desktop idle shows head, neck, suit, shirt and tie. No arms are visible. The shoulders run to the panel edges. The face is front-on and centred. |
| 3b | 360 px view usable | PASS | Head and shoulders fill the short strip. The face is small but clear and the chat is usable. |
| 3c | A mouth-open frame is clearly open | PASS | Desktop speech1 shows a clearly open mouth. The dev `?mouth=aa` frame is clearly open. The 360 px speech1 frame shows only a slight opening, so mouth movement is subtle at that size. |

Observation: in `rocketbox-chat-dev-aa.png` the eyes look narrowed, not rolled up. The report describes that frame as an eyes-rolled bug from before the gaze fix. The image does not show that.

## 4. Browser check

| # | Item | Result | Evidence |
|---|------|--------|----------|
| 4a | `/chat?mouth=aa` renders with no console errors | UNVERIFIED | The Browser pane is hidden and draws nothing. `/chat` redirects to `/` in the pane because the pane has no stored session id (`App.jsx:24-25`). The headless `chatflow.mjs` needs `AE_SESSION`, which I did not have, so I did not run it. |
| 4b | `/dev/avatar?mouth=aa` renders, no errors (supplementary) | PASS | One canvas. `__rocketboxFrames` rose from 14 to 17 in about 1 s. `viseme_aa` = 1 and `eyeBlinkLeft` = 0. The console has no error entries. |
| 4c | `/dev/rocketbox` renders, no errors (supplementary) | PASS | Canvas 975x1219, `data-ready="1"`, no error entries. |
| 4d | Headless `stageshot.mjs` re-run | UNVERIFIED | Not run. It would overwrite the implementer's screenshots in `live/`. |

Note: the pane showed Vite HMR messages from my own temporary config edit in item 5. These are expected and not errors.

## 5. Toon switch

| # | Item | Result | Evidence |
|---|------|--------|----------|
| 5a | Switching to `'toon'` is a one-line change | PASS | `ACTIVE_AVATAR` is defined once, on line 66. Its only readers are the `resolveAvatar` default, `AvatarStage` and `AvatarDevPage`. |
| 5b | Toon tests still pass with `ACTIVE_AVATAR = 'toon'` | PASS | 8 of 9 files in `src/avatar` passed. This includes `toon/buildToonAvatar`, `toon/mouth`, `toon/motion`, `rocketbox/lipsync` and `rocketbox/pose`. The one failing test is `avatar.config.test.js` "defaults to the Rocketbox male avatar", which hard-codes `'rocketbox'`. That failure is expected. |
| 5c | File left unmodified | PASS | SHA-256 before and after the toggle is identical: `0e8fc85045c3484b7ed50bc10a1db72dc04c232b0b80b31a6c113592811db17f`. The line reads `ACTIVE_AVATAR = 'rocketbox'`. |

## Other notes

- `frontend/dist/` was regenerated by my `npm run build`. It is a build output and not tracked changes.
- No file was created other than this report and the logs in `tools-scratch/`.
