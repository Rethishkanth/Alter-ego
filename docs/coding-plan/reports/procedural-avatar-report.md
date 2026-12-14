# Procedural cartoon avatar (phase 1)

The downloaded VRM "Blob" is replaced by a cartoon head and shoulders built from three.js shapes in code. Its large mouth has six shapes and blends between them while speech plays. Blob is still available behind a switch in the config.

Nothing was committed. No packages, models or textures were added.

## What was built

New files, all in `frontend/src/avatar/toon/`:

| File | Purpose |
| --- | --- |
| `buildToonAvatar.js` | Builds the avatar from plain three.js: a deformed-sphere head with cheek blush in vertex colours, eyes, lids, lashes, brows, nose, ears, a hair cap plus 5 rounded chunks, a neck, a lathe torso and a collar. Also builds the mouth, plus `updateMouthGeometry`, `headFront` and `countTriangles`. |
| `mouth.js` | Pure functions: the six shape parameter tables, weight normalising, blending, easing, the loudness-to-shape pattern, an envelope follower, and sampling of the mouth curves. |
| `motion.js` | Pure functions: the blink curve and schedule, eye darts, brow pose and a light speaking nod. |
| `ToonAvatar.jsx` | The React Three Fiber component. It exposes the mouth, blink and viseme API through a ref and animates everything in `useFrame`. |
| `mouth.test.js`, `motion.test.js`, `buildToonAvatar.test.js` | Vitest tests. |
| `../dev/AvatarDevPage.jsx` | Check page for development builds only, at `/dev/avatar`. |

Changed files:

- `avatar.config.js`: adds the `toon` entry (`format: 'procedural'`, a look with skin, hair, eye and shirt colours, and framing), the `SKIN_TONES` presets (light, medium, tan, deep), the `HAIR_COLOURS` presets (black, darkBrown, auburn, blonde), and `resolveAvatar` / `resolveLook`. `ACTIVE_AVATAR = 'toon'`. Set it to `'twin'` to get the VRM back.
- `AvatarStage.jsx`: picks the procedural or VRM path from the config. The procedural path skips the file check, uses its own soft lighting with no tone mapping (`flat`), and honours `?mouth=` and `?eyes=closed` only when `import.meta.env.DEV` is true. `AvatarModel` (three-vrm) is now `lazy()`, so its code only loads when the VRM fallback is on.
- `LipSyncDriver.jsx`: blink timing now comes from `motion.stepBlink`, which is shared and tested. The amplitude and `window.__alteregoLipSync` logic is unchanged.
- `useAvatarFile.js`: a `null` url returns `'none'` without sending a request.
- `AvatarModel.jsx`: its default avatar id is now `'twin'`.
- `App.jsx`: adds the `/dev/avatar` route only when `import.meta.env.DEV` is true. It is not in the production bundle; I checked that no dev chunk appears in `dist/`.
- `.eslintrc.cjs`: `groundColor` is added to the r3f prop allow-list, for the hemisphere light.
- `.claude/launch.json` (new, untracked): used to start the Vite dev server for the preview.

The poster fallbacks still work. `ChatPage`'s `Suspense` poster and low-power poster are untouched. The `ErrorBoundary` poster ("could not be shown on this device") still wraps the Canvas, so a missing WebGL context falls back as before. The VRM path still shows its missing-file and loading posters.

## Mouth API

Shapes, from `MOUTH_SHAPES`: `closed`, `small`, `ah`, `ee`, `oo`, `fv`.

Each shape is a set of 11 numbers: width, openTop, openBottom, square (superellipse exponent), smile, upperLip, lowerLip, pucker, teeth, tongue and lipTuck. A blend is the weighted average of those numbers. Every frame, the mouth geometry is rebuilt from the blended numbers as five strips: a dark interior with depth shading, the tongue, an upper teeth strip, the upper lip and the lower lip. That is about 720 triangles. Any blend therefore gives a valid mouth, and weights are eased in a way that does not depend on frame rate (`easeMouthWeights`).

Ref API on `ToonAvatar` (reach it through `avatarRef` in `AvatarStage`):

```js
setMouthShape(name, weight = 1)   // hold one shape at weight; the rest is 'closed'
setMouthWeights({ ah: 0.6, ee: 0.2 }) // hold an explicit blend (normalised; closed fills the remainder)
releaseMouth()                    // go back to automatic (amplitude-driven)
setViseme({ aa, ih, ou, ee, oh }) // existing driver contract; the loudest value is taken as amplitude
setBlink(left, right)             // 0 open .. 1 shut
```

Pure helpers in `mouth.js` are `normalizeMouthWeights`, `shapeWeights`, `blendMouthParams`, `easeMouthWeights`, `amplitudeToMouthWeights(amplitude, t)`, `followAmplitude` and `mouthCurves`.

## How lip-sync is wired

1. `LipSyncDriver` runs as before. Each frame it calls `avatar.setViseme(weights)` with band-energy weights, which sit around 0.46 during server TTS, or with `proceduralViseme` for browser speech.
2. `ToonAvatar` takes the loudest weight as the amplitude. It runs that through an envelope follower (fast rise, slow fall) so the 8 Hz wobble of the signal does not snap the mouth shut.
3. `amplitudeToMouthWeights(envelope, t)` steps through a fixed pattern (`ah ee small oo ah fv ee ah small oo ee ah`) at 5.5 syllables per second. Each syllable opens quickly and partly closes again, and louder speech opens wider.
4. When the signal is silent the envelope falls to exactly 0 within about half a second, and the mouth closes.

While speech is playing, the brows lift now and then and the head adds a small nod.

Other motion:
- Blinks: a 70 ms close, 40 ms hold and 120 ms open, every 2.2 to 5.6 seconds, with an 18% chance of a double blink. The upper lid swings down and the lower lid rises to meet it, so a closed eye shows a downward lash curve.
- Breathing, and a slow head bob and tilt (from `idle.js`).
- Eye darts every 0.6 to 2.8 seconds.

With `prefers-reduced-motion: reduce`, I followed the `idle.js` convention: head sway, breathing, eye darts, brow movement and the nod are all off. Blinks and the mouth still run, because the mouth carries meaning.

## Results

- `npm run lint`: 0 errors, 0 warnings.
- `npm test`: 19 files, 98 tests, all passing. The new avatar tests are 22 for the mouth, 9 for motion and 5 for the build, plus a rewritten config test file (13 tests) and 1 new `useAvatarFile` test.
- `npm run build`: OK.
  - Entry chunk `index-*.js`: 170.79 kB, **56.19 kB gzip**. It was 56.07 kB before; the difference is the dev-route guard.
  - `AvatarStage` chunk: 907 kB, 245.2 kB gzip. This is mostly three and r3f, and it is lazy as before.
  - The VRM loader is now its own lazy chunk, `AvatarModel`, at 51.9 kB gzip. It is not fetched while `toon` is active.
- Triangle count: **7,188**. This is more than "a few thousand". The biggest costs are the hair (about 1,750), the head (1,344), the two eyes (about 1,200) and the mouth (about 720). The test caps it at 8,000. If you want a hard limit of about 5k, the easiest cuts are fewer hair segments and fewer head segments, but the silhouette starts to look faceted.

## Screenshots

All in `C:\dev\alterego\live\`. They were taken with headless Edge (SwiftShader) against the dev server's `/dev/avatar` page. Each image has its shape name as a heading.

- `avatar-mouth-{closed,small,ah,ee,oo,fv}.png`: desktop, 4:5 panel.
- `avatar-phone360-{closed,small,ah,ee,oo,fv}.png`: 360 px wide page with the short, wide chat strip used on phones (the "wide" framing).
- `avatar-grid.png`: all six shapes side by side, labelled.
- `avatar-blink.png`: eyes shut.
- `avatar-desktop-close.png`: large close-up.
- `avatar-speaking-sequence.png`: five frames about 70 ms apart, taken with simulated speech running through the real `LipSyncDriver`.

To reproduce: run `npm run dev`, then open `/dev/avatar?mouth=ah`, `?grid=1`, `?speak=1`, `?eyes=closed`, `?panel=phone&frame=360` or `?close=1`.

I could not view the avatar on the real `/chat` page. The backend on 127.0.0.1:8000 was not running (connection refused), so `ReadyGuard` redirects, and I did not start it. `ChatPage` already renders `AvatarStage` with no changes, and the existing ChatPage tests pass. The dev page renders the same `AvatarStage` the chat page uses.

## Honest assessment

It reads as a friendly, toy-like cartoon person. The head is big, the neck slim and the shoulders rounded. The eyes are big and glossy with highlights and lash lines, the cheeks have soft blush, and the shading is soft. The mouth is clearly readable at desktop size and still readable in the 360 px phone strip; that was the main goal. `ah`, `ee`, `oo` and `closed` are unmistakable. `small` is clear. `fv` reads as "upper teeth on the lower lip", but at phone size it could be mistaken for a tight grin.

Next to real Snapchat 3D Bitmoji it is clearly simpler and a step below. It is in the same family, not the same quality.

- **Hair** is the weakest part. It is a cap plus rounded chunks, so you can see the joins and a slightly helmet-like outline. There are no strands, tapering or soft blending like Bitmoji hair.
- **No sculpted features.** The nose is three small spheres, and there are no cheekbones, smile folds or chin definition. Bitmoji faces are sculpted meshes with subtle forms.
- **Eyes** look good, but they are a little wide and staring at rest compared with Bitmoji's softer almond lids.
- **Mouth** is a coloured strip that sits on the face surface (offset a little in front), not a real cut-out. That is fine head-on, but from a steep side angle it would show. The camera never goes there.
- **Body** is a plain lathe torso with a collar ring. It has no arms and no clothing detail.
- **Only one look** has been tuned: medium skin and dark-brown hair, a male short-hair style. The other skin and hair presets are wired in and tested but I have not reviewed them visually.

## Known weaknesses

- The mouth pattern is decorative, not phonetic: it does not match the actual sounds. That is intended for phase 1.
- When the signal goes silent the mouth closes about 0.3 to 0.5 seconds later, because of the envelope release.
- The hair and the head can show small creases where chunks meet.
- The triangle count is 7.2k, above the "few thousand" target.
- The lighting is set inside `AvatarStage`. If a different background is used, the light levels may need tuning.
- Screenshots were rendered with SwiftShader. Real GPUs will look the same or smoother, but this was not checked on a phone.

## What the later viseme-timeline phase needs

- **Drive the mouth explicitly.** Call `setMouthWeights(weights)` every frame from the timeline (or `setMouthShape(name, w)` for single shapes), and call `releaseMouth()` when the timeline ends so the amplitude fallback takes over again. The ease (rate 30 per second for manual input) already smooths between targets. If the timeline does its own coarticulation, expose `rate` or allow 0 easing.
- **Map phonemes to the six shapes.** For example: AA/AH/AY to `ah`; IY/EH/IH and S/Z to `ee`; UW/OW/W to `oo`; F/V to `fv`; M/B/P to `closed` (brief, at full weight); everything else to `small`. More shapes, such as `th` with the tongue out or `ch` with rounded teeth, can be added as rows in `MOUTH_PARAMS` with no geometry changes.
- **Timing.** The timeline must be in the audio clock's time base. `useAudioPlayer` will need to expose the playback position (for example `audio.currentTime` or the AudioContext start time) so `LipSyncDriver` can look up the current viseme instead of the analyser. `LipSyncDriver` is the natural place to switch between the timeline and amplitude modes.
- **Optional.** Feed the amplitude into the openness scale even in timeline mode (`weight *= envelope`) so loud and quiet words differ, and use `browPose`'s `speaking` input for emphasis on stressed syllables.
