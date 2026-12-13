# Phase 08: Self-hosted VRM avatar with lip-sync

## Goal

Bring the avatar back without any third-party avatar service: a self-hosted VRM 1.0 file loaded with `@pixiv/three-vrm`, behind a small avatar module with a **viseme mapping layer** (`aa, ih, ou, ee, oh` + blinks). Mouth shapes are driven by the real server audio (analyser band energies from phase 07's player), with a procedural fallback for the browser voice. If the file is missing or WebGL fails, a static poster is shown. The three.js code lives in a lazy chunk. Also resolve the three/drei peer-dependency conflict. Fixes F-29..F-32, F-27, and goal "avatar speaks".

## Prerequisites

- Phase 07 checker verdict has zero FAIL.
- For LIVE avatar items: `APPROVED: G-AVATAR` meaning the owner has placed `frontend/public/avatars/twin.vrm` (decision D4; licence must allow redistribution if the repo is public).

## Safety rules for this phase

S1-S11. Do not download avatar files yourself; the owner supplies the VRM. No CDN assets at runtime (no drei `Environment` presets, no remote textures, no remote fonts). Check `df -h /e` before `npm install`.

## Dependencies

Frontend add: `@pixiv/three-vrm` (pin exact). Upgrade `three` to an exact version that satisfies every declared peer: `@pixiv/three-vrm` (check with `npm view @pixiv/three-vrm@<chosen> peerDependencies`), `@monogrid/gainmap-js` (`>= 0.159.0`), `three-mesh-bvh` (`>= 0.151.0`), drei 9.122 (`>= 0.137`), fiber 8.18 (`>= 0.133`). Choose the newest `three` that the chosen three-vrm and drei 9 both accept; write the reasoning and versions in the report. Remove: none (visage was removed in phase 06 under G-DEP-RM).

## Model needed

None.

---

## Task cards

### P08-T01 Dependency upgrade

1. `npm view @pixiv/three-vrm version peerDependencies` and `npm view @react-three/drei@9.122.0 peerDependencies` (paste).
2. `npm install --save-exact three@<x.y.z> @pixiv/three-vrm@<a.b.c>` **without** `--legacy-peer-deps` if G-DEP-RM was approved in phase 06 (visage gone). If npm reports `ERESOLVE`, paste the message and fall back to `--legacy-peer-deps`, marking P08-E03 as deviated.
3. `npm ls three` must show one deduplicated version and no `UNMET PEER` / `invalid` lines.

### P08-T02 Avatar module: `frontend/src/avatar/`

- `avatar.config.js`:

```js
export const AVATARS = {
  twin: {
    format: "vrm",
    url: "/avatars/twin.vrm",
    framing: { face: { pos: [0, 1.45, 0.75], target: [0, 1.4, 0] }, body: { pos: [0, 1.1, 2.6], target: [0, 1.0, 0] } },
    visemeMap: { aa: "aa", ih: "ih", ou: "ou", ee: "ee", oh: "oh", blinkL: "blinkLeft", blinkR: "blinkRight" },
  },
};
export const ACTIVE_AVATAR = "twin";
```

- `visemes.js` (pure, no three import):
  - `createLipSyncState()` -> `{ max: 1e-3, weights: {aa:0, ih:0, ou:0, ee:0, oh:0} }`
  - `bandEnergiesToVisemes(freq: Uint8Array, sampleRate: number, fftSize: number, state) -> weights`: average magnitude in bands 200-800 Hz (`ou`, `oh`), 800-2000 Hz (`aa`), 2000-4000 Hz (`ee`, `ih`); normalise by a running max that decays 0.5% per frame; gate values under 0.08 to 0; smooth per frame with attack 0.5 (rising) and release 0.15 (falling); clamp 0..1.
  - `proceduralViseme(tSeconds, speaking: boolean) -> weights` (aa oscillates at 8 Hz between 0.1 and 0.7 while speaking; all 0 otherwise).
  - `nextBlinkDelayMs(rand = Math.random) -> number` in [2500, 6000].
- `useAvatarFile(url)` hook: `fetch(url, {method: "HEAD"})`; returns `"loading" | "present" | "missing"`.
- `AvatarModel.jsx`: loads the VRM with `GLTFLoader` + `VRMLoaderPlugin` (via `useLoader(GLTFLoader, url, loader => loader.register(p => new VRMLoaderPlugin(p)))`), takes `gltf.userData.vrm`, rotates it to face the camera if needed (`VRMUtils.rotateVRM0` for VRM 0.x files), exposes an imperative handle `{ setViseme(weights), setBlink(l, r) }` that maps through `visemeMap` to `vrm.expressionManager.setValue(name, value)`; calls `vrm.update(delta)` in `useFrame`; on unmount `VRMUtils.deepDispose(vrm.scene)` (F-30).
- `LipSyncDriver.jsx`: in `useFrame`, if the player's `source === "server"` and `playing`, read `analyser.getByteFrequencyData` into a reused `Uint8Array` and call `bandEnergiesToVisemes`; if `source === "browser"` and speaking, use `proceduralViseme`; else ease all to 0. Blink scheduling with `nextBlinkDelayMs`. In development builds only (`import.meta.env.DEV`), write `window.__alteregoLipSync = { lastAa, maxAaDuringPlayback, maxAaWhileSilent }` for the LIVE check.
- `AvatarPoster.jsx`: static inline SVG illustration plus a caption; when the file is missing the caption reads "Add your avatar at frontend/public/avatars/twin.vrm".
- `AvatarStage.jsx` (default export, lazy-loaded): `useAvatarFile`; `missing` -> `AvatarPoster`; else `<Canvas dpr={[1, 1.5]} camera=...>` with local lights only (ambient + directional; **no** drei `Environment`), the framing from config, `AvatarModel` + `LipSyncDriver`, wrapped in `ErrorBoundary` whose fallback is `AvatarPoster` (WebGL or load failure). Pause rendering (`frameloop="demand"`) when the tab is hidden.

### P08-T03 Chat page integration

`ChatPage.jsx`: replace `AvatarPlaceholder` with `const AvatarStage = React.lazy(() => import("../avatar/AvatarStage.jsx"))` inside `Suspense` (fallback `AvatarPoster`), passing the audio player (`analyser`, `playing`, `source`) from `useAudioPlayer`. Update `ErrorBoundary.jsx` text to a friendly line (no "Avatar Failed to Load" developer wording).

### P08-T04 Tests (Vitest)

- `src/avatar/visemes.test.js`: `silence gives near-zero weights` (all < 0.05 after 30 frames of zeros), `mid band drives aa`, `attack faster than release`, `procedural viseme oscillates while speaking and is zero when silent`, `blink delay within bounds`.
- `src/avatar/avatar.config.test.js`: `viseme map covers aa ih ou ee oh blinkL blinkR`.
- `src/avatar/useAvatarFile.test.jsx`: `missing file returns missing` (mock fetch 404), `present file returns present`.

### P08-T05 Delete the old avatar code

See Delete list. Then lint, test, build.

### P08-T06 LIVE checks

`npm run build`; then with `npm run dev -- --host 127.0.0.1` and the backend running: without `twin.vrm` the poster shows the "Add your avatar" caption; with the owner's file (G-AVATAR) the avatar renders, blinks, and the mouth moves only while a reply plays (read `window.__alteregoLipSync` in the browser console after one reply: `maxAaDuringPlayback > 0.2`, `maxAaWhileSilent < 0.05`).

### P08-T07 Report

## Delete list

- `frontend/src/components/AvatarScene.jsx`
- `frontend/src/components/3d/Avatar.jsx` (and the `3d/` folder if empty)
- `frontend/src/utils/LipSyncController.js` (and `utils/` if empty)
- `frontend/src/components/AvatarPlaceholder.jsx`

## Do not touch

`backend/`, `frontend/src/api/`, `frontend/src/hooks/useAudioPlayer.js` (read its outputs only; if a small export is missing, add it without changing behaviour and say so in the report).

---

## Expected Outcome

| ID | Label | Check | Expected |
|---|---|---|---|
| P08-E01 | STATIC | `grep -cE "\"@pixiv/three-vrm\": \"[0-9]" frontend/package.json` and `grep -cE "\"three\": \"[0-9]" frontend/package.json` | `1` and `1` (exact pins, no `^`/`~`). |
| P08-E02 | STATIC | `grep -oE "\"three\": \"[0-9.]+\"" frontend/package.json` | Version minor `>= 159` (e.g. `0.16x` or higher). |
| P08-E03 | TEST | `cd frontend && npm ls three` | Exit 0; one version of `three`; no `UNMET PEER` or `invalid`. |
| P08-E04 | STATIC | Global G-15 (`readyplayer`) | No output. |
| P08-E05 | STATIC | `grep -rn "Environment\|models\.readyplayer\|https://" frontend/src/avatar` | No output (no CDN assets). |
| P08-E06 | STATIC | `grep -n "VRMLoaderPlugin" frontend/src/avatar/AvatarModel.jsx` and `grep -n "deepDispose" frontend/src/avatar/AvatarModel.jsx` | One or more lines each. |
| P08-E07 | STATIC | `grep -c "aa\|ih\|ou\|ee\|oh\|blinkLeft\|blinkRight" frontend/src/avatar/avatar.config.js` | `1` or more, and the test P08-E10 passes. |
| P08-E08 | STATIC | Every Delete-list path | Absent. |
| P08-E09 | STATIC | `grep -n "lazy(" frontend/src/pages/ChatPage.jsx` | A lazy import of `AvatarStage`. |
| P08-E10 | TEST | `cd frontend && npm run test` | Exit 0; includes `visemes.test.js`, `avatar.config.test.js`, `useAvatarFile.test.jsx`. |
| P08-E11 | TEST | `cd frontend && npm run lint && npm run build` | Exit 0. |
| P08-E12 | TEST | `cd frontend && grep -l "VRMLoaderPlugin" dist/assets/index-*.js` | No output (three-vrm is not in the entry chunk). |
| P08-E13 | TEST | `cd frontend && grep -l "VRMLoaderPlugin" dist/assets/*.js` | At least one non-entry chunk. |
| P08-E14 | STATIC | `grep -n "__alteregoLipSync" frontend/src/avatar/LipSyncDriver.jsx` and `grep -n "import.meta.env.DEV" frontend/src/avatar/LipSyncDriver.jsx` | Both present (debug hook only in dev). |
| P08-E15 | LIVE | Browser without `twin.vrm` | Poster with caption "Add your avatar at frontend/public/avatars/twin.vrm" (written observation). |
| P08-E16 | LIVE [GATED: G-AVATAR] | Browser with the owner's VRM, one spoken reply | `window.__alteregoLipSync.maxAaDuringPlayback > 0.2` and `maxAaWhileSilent < 0.05` (paste values); avatar blinks. |

---

## Phase Report Template

Copy to `docs/coding-plan/reports/phase-08-report.md`:

```markdown
# Phase 08 report
PY=<interpreter path used>
Approvals received: <G-AVATAR yes/no>
Chosen versions: three=<x.y.z> @pixiv/three-vrm=<a.b.c> (reasoning: <peer ranges pasted>)

| ID | Status (done/partial/not done/deviated/deferred (gate not approved)) | Evidence (command + actual output, or file:line) | Deviation notes |
|---|---|---|---|
| P08-E01 | | | |
| P08-E02 | | | |
| P08-E03 | | | |
| P08-E04 | | | |
| P08-E05 | | | |
| P08-E06 | | | |
| P08-E07 | | | |
| P08-E08 | | | |
| P08-E09 | | | |
| P08-E10 | | | |
| P08-E11 | | | |
| P08-E12 | | | |
| P08-E13 | | | |
| P08-E14 | | | |
| P08-E15 | | | |
| P08-E16 | | | |

## Files changed (created / modified / deleted)
## Decisions made during the phase
## Blockers / questions for the owner
```
