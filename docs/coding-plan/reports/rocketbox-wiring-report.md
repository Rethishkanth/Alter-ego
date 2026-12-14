# Rocketbox male avatar wired into the chat page

Nothing was committed. `ACTIVE_AVATAR` is now `'rocketbox'`; `'toon'` and `'twin'` still work by changing that constant.

## Files

New, in `frontend/src/avatar/rocketbox/`:
- `RocketboxAvatar.jsx`: loads `male.glb` (GLTFLoader + MeshoptDecoder), clones it with SkeletonUtils, sets `frustumCulled = false`, lowers the arms, runs lip-sync, blinks, brows, gaze, sway and breathing.
- `RocketboxLights.jsx`: built-in `RoomEnvironment` through PMREM (intensity 0.45), hemisphere light, warm key, cool fill, rim from behind. No external files.
- `RocketboxScene.jsx`: lights plus avatar; this is the one lazy import from the stage.
- `lipsync.js` (+ `lipsync.test.js`): pure viseme cycle, smoothing, shorthand names.
- `pose.js` (+ `pose.test.js`): `lowerArms` and `applyWorldRotation` (world-axis bone posing, tested on a small bone rig).

Changed: `avatar.config.js` (+ test), `AvatarStage.jsx`, `dev/AvatarDevPage.jsx`, `README.md` (avatar row, intro line, licence paragraph: Microsoft Rocketbox, MIT, licence file kept).
Dev only: `window.__rocketboxMorphs` and `window.__rocketboxFrames` (guarded by `import.meta.env.DEV`).

## API

`RocketboxAvatar` ref: `setViseme({aa, ih, ou, ee, oh})` (what `LipSyncDriver` calls; only the loudness is used), `setMouthShape(name, weight)`, `setMouthWeights({viseme_aa: 0.5, ...})`, `releaseMouth()`, `setBlink(l, r)`. Props `forcedMouth`, `forcedBlink`, `still` mirror the toon avatar. `LipSyncDriver` is unchanged, including its blink schedule (`stepBlink`) and `window.__alteregoLipSync`.

## Lip-sync

Loudness goes through an envelope (attack 28/s, release 30/s). While loud, the target viseme changes every 0.13 s through `viseme_aa, E, O, aa, I, PP, aa, U, E, FF, O, aa` (with an occasional skipped step), every weight eases at 28/s, scaled by loudness and capped at 0.9. Under a 0.05 envelope the target is zero and weights snap to exactly 0, so the mouth is closed within 0.2 s (tested). Morphs are written on every mesh that has the dictionary.

## Idle motion

Blink: `eyeBlinkLeft/Right` from the shared blink timing. Brows: `browInnerUp`, lifts while talking. Gaze: `eyeLook*` morphs with the toon gaze darts, kept small (0.18 horizontal, 0.08 vertical; at 0.45 the eyes rolled up and looked bad). Sway: `Head` (65 percent), `Bip01_Neck` (35 percent), plus a speaking nod, all in world axes from the shared `idlePose`. Breath: a small pitch of `Bip01_Spine2`. `prefers-reduced-motion` (`matchMedia`, same as the others) stops sway, brows, gaze and breath; blinks and mouth keep working. Reduced motion was not exercised in a browser, only by code path.

## Arms

Both: head-and-shoulders crop (about 0.44 m wide at the face distance, so the spread arms fall outside the 4:5 panel) and `lowerArms(scene, 40)`. It rotates each `*UpperArm` bone 40 degrees about the world Z axis toward the body (side chosen from world X), converted to a local quaternion, once at load. This also covers the wide phone strip, where the crop alone would show the arms. Result in the screenshots: shoulders and sleeves run to the frame edge, no elbows or hands, no visible shoulder pinching.

## Numbers

- `npm run lint`: 0 warnings. `npm test`: 21 files, 118 tests passing (20 new in `lipsync.test.js`, `pose.test.js`; config tests updated). `npm run build`: OK.
- Entry chunk `index-*.js`: 170.80 kB, **56.20 kB gzip** (unchanged). Lazy: `RocketboxScene` 34.32 kB (10.68 gzip), `GLTFLoader` 47.03 kB (14.01 gzip, shared), `AvatarStage` 907.75 kB (245.35 gzip, three and r3f, as before). The 1.0 MB GLB is fetched at runtime.

## Screenshots (`C:\dev\alterego\live\`)

Headless Edge with SwiftShader, driven by `tools-scratch/scripts/chatflow.mjs` (real chat page) and `stageshot.mjs` (dev page). The Browser pane was hidden and does not draw frames, so it was used only to read the session id and console.
- `rocketbox-chat-desktop-idle.png`, `-speech1.png`, `-speech2.png`, `-speech3.png`: 1280x800 chat page; speech1 shows a clear open `aa`-type mouth, speech3 a smaller mouth. Face, suit and tie read well; framing is head to mid-chest and the arms are gone. Looks like a decent game-style business avatar, not photoreal.
- `rocketbox-chat-phone360-idle.png`, `-speech1..3.png`: 360 px wide. Head and shoulders in the short strip; the face is small but clear. Mouth movement is visible on some frames and subtle on others.
- `rocketbox-chat-dev-aa.png`, `-dev-idle.png`, `-dev-phone.png`: dev page, `?mouth=aa`, idle, `?panel=phone&frame=360&mouth=O`. The first `dev-aa` shot shows the eyes-rolled-up bug before I reduced the gaze; the later ones are fine.

## Verified live, and what was not

Live, through the real UI: uploaded `test_data/Takeout.zip` by the landing page file input, the job finished and `/chat` opened; enabled Speak replies, sent two questions, the backend (Kokoro TTS) audio played and the mouth moved. `window.__alteregoLipSync` reported `maxAaDuringPlayback` about 0.78 to 0.84 and `maxAaWhileSilent` 0, and the viseme weights were 0.75 to 0.82 during speech and 0 before it. Both desktop and 360 px.
Not verified: the mouth closing time in a browser (unit test only), reduced motion, the no-WebGL fallback and poster (code path unchanged: `ErrorBoundary` and `AvatarPoster`, which shows the existing flat bust illustration; I did not make a Rocketbox poster), the `toon` and `twin` fallbacks rendering after this change (config and tests only), real GPU performance (SwiftShader only), and the microphone path.
`/dev/avatar?mouth=aa|E|I|O|U|PP|FF|closed` (any `viseme_*` name too), `?speak=1`, `?eyes=closed`, `?panel=phone`, `?frame=360`, `?grid=1`, `?avatar=toon|twin|rocketbox`; `/chat?mouth=aa` also works in dev. All dev only.

## Known weaknesses

- Hair is a low-poly shape with a faceted top outline; skin is matte (roughness 1, no subsurface), a little powdery.
- Eyes barely move: the `eyeLook*` morphs are strong and had to be kept tiny, so the gaze is nearly fixed. Eye bones are not used.
- Lip shapes follow loudness, not words; FF and PP are subtle at chat size.
- The 1 MB GLB plus two other GLB files ship in `dist/avatars/rocketbox/` (the female.glb is unused).
- Loading shows an empty canvas until the GLB arrives (Suspense fallback is null); the existing poster appears only if the HEAD check fails.

## For a real viseme timeline later

The TTS engine must return timed phonemes (Kokoro can, via its phoneme output) or the server must align audio to text. Map phonemes to the 15 Oculus visemes (`viseme_sil ... viseme_U`, all present), replace `pickViseme(t)` with a lookup on audio playback time (use `AudioContext.currentTime`, not wall clock), add coarticulation by overlapping 60 to 100 ms blends, keep amplitude as a gain, and optionally add `jawOpen`, `mouthFunnel` and `mouthPucker` for rounder vowels. `stepLipSync`'s smoothing and the closing test can be kept.
