# Microsoft Rocketbox avatars: inspection and preview (stage 1)

Source files: `C:\dev\alterego\tools-scratch\rocketbox\` (female.glb 821 KB, male.glb 1.0 MB, LICENSE).
Copied to `frontend/public/avatars/rocketbox/` with `LICENSE-ROCKETBOX.txt` and `NOTICE.txt`
(Microsoft Rocketbox, Copyright (c) 2020 Microsoft, MIT, github.com/microsoft/Microsoft-Rocketbox).
The LICENSE text says female.glb is "Rocketbox business female 04" and male.glb is "business male 01".

Nothing was wired into the chat page; the toon avatar is untouched. Nothing was committed.

## File structure

How I checked: the glTF JSON chunk was read with a small Node script outside the repo
(`tools-scratch/scripts/inspect-glb.mjs`). Runtime values (bounding box, bone positions, texture
sizes) come from loading the GLBs in the dev page.

| | female.glb | male.glb |
| --- | --- | --- |
| Generator | glTF-Transform v4.5.0 | same |
| Required extensions | `EXT_meshopt_compression`, `EXT_texture_webp`, `KHR_mesh_quantization` | same |
| Meshes | 1 skinned mesh `f020_hipoly_81_bones_opacity`, 9 primitives (three.js makes 9 SkinnedMeshes) | 1 skinned mesh `m005_hipoly_81_bones_opacity`, 11 primitives |
| Triangles | 8,270 (5,543 vertices) | 7,435 (5,008 vertices) |
| Skin | 1 skin, 80 joints, skeleton root `Bip01_Spine1` | 1 skin, 80 joints, root `Bip01_Pelvis` |
| Animations | none | none |
| Materials | `f020_body`, `f020_head` (opaque, base colour + normal map), `f020_opacity` (alpha BLEND, base colour only: hair edges, lashes, brows) | `m005_body`, `m005_head`, `m005_opacity`, same layout |
| Textures | 5 WebP: body/head base colour and normal at 1024x1024, opacity 1024x512 (about 300 KB total) | 5 WebP, all 1024x1024 (about 455 KB; the opacity map is 288 KB) |
| PBR values | metallic 0, roughness 1 (default) on all materials | same |
| Vertex colours | `COLOR_0` present and used by three.js | `COLOR_0` not used (three reports `vertexColors: false`) |

### Morph targets

Both files have the same 67 targets, in the same order, on every primitive:

- 15 Oculus visemes: `viseme_sil, viseme_PP, viseme_FF, viseme_TH, viseme_DD, viseme_kk, viseme_CH, viseme_SS, viseme_nn, viseme_RR, viseme_aa, viseme_E, viseme_I, viseme_O, viseme_U`
- 52 ARKit blend shapes: `browDownLeft, browDownRight, browInnerUp, browOuterUpLeft, browOuterUpRight, cheekPuff, cheekSquintLeft, cheekSquintRight, eyeBlinkLeft, eyeBlinkRight, eyeLookDownLeft, eyeLookDownRight, eyeLookInLeft, eyeLookInRight, eyeLookOutLeft, eyeLookOutRight, eyeLookUpLeft, eyeLookUpRight, eyeSquintLeft, eyeSquintRight, eyeWideLeft, eyeWideRight, jawForward, jawLeft, jawOpen, jawRight, mouthClose, mouthDimpleLeft, mouthDimpleRight, mouthFrownLeft, mouthFrownRight, mouthFunnel, mouthLeft, mouthLowerDownLeft, mouthLowerDownRight, mouthPressLeft, mouthPressRight, mouthPucker, mouthRight, mouthRollLower, mouthRollUpper, mouthShrugLower, mouthShrugUpper, mouthSmileLeft, mouthSmileRight, mouthStretchLeft, mouthStretchRight, mouthUpperUpLeft, mouthUpperUpRight, noseSneerLeft, noseSneerRight, tongueOut`

Names come from `mesh.extras.targetNames`, so three.js fills `morphTargetDictionary` with them.
Every primitive carries all 67 targets, so a viseme has to be set on all 9 or 11 SkinnedMeshes.
The preview does that.

### Bones (head and neck)

Both use the 3ds Max Biped naming: `Bip01_Neck`, `Head` (not `Bip01_Head`), `Bip01_MJaw`,
`Bip01_MTongue`, `Bip01_LEye` / `Bip01_REye`, `Bip01_L/REyeBlinkTop`, `Bip01_L/REyeBlinkBottom`,
eyebrow bones (`Bip01_L/R Inner/OuterEyebrow`, `Bip01_MMiddleEyebrow`), and mouth, cheek and nose bones
(`Bip01_MUpperLip`, `Bip01_MBottomLip`, `Bip01_L/RMouthCorner`, `Bip01_L/RCheek`, `Bip01_MNose`, ...).
Each also has the full body: spine, arms and five fingers per hand, legs and toes.

World positions in the bind pose, in metres:

| | female | male |
| --- | --- | --- |
| `Bip01_Neck` | (0, 1.429, -0.070) | (0, 1.432, -0.012) |
| `Head` | (0, 1.497, -0.055) | (0, 1.494, 0.008) |
| Eyes (L / R) | (+/-0.029, 1.585, 0.029) | (+/-0.030, 1.588, 0.089) |

### Scale, orientation, bounding box

- Units are metres, Y is up and the face points to +Z (toward a default three.js camera). No rotation fix is needed.
- Both models are exactly 1.70 m tall. The importer scale is baked into the node and bind matrices.
- Bind-pose bounding box: female x -0.597..0.597, y 0..1.70, z -0.209..0.125. Male x -0.634..0.634, y 0..1.70, z -0.137..0.194. The width comes from the arms: the bind pose is an A-pose with the arms at roughly 45 degrees, so the arms spread out of a head-and-shoulders frame.
- **Gotcha:** the meshes are quantised (`KHR_mesh_quantization`), and three's skinned bounding spheres come out in the source centimetre units (radius around 87). The frustum test then culls the whole avatar and you get an empty canvas. The fix is `frustumCulled = false` on the meshes, or recomputing the spheres after skinning. The preview does the first.

## Preview page

`frontend/src/avatar/dev/RocketboxDevPage.jsx`, at `/dev/rocketbox`. Like `/dev/avatar`, the route is
only added when `import.meta.env.DEV` is true (`App.jsx`).

- Loading: `GLTFLoader` + `MeshoptDecoder` through r3f `useLoader`. Each canvas gets its own `SkeletonUtils.clone`.
- Light: three's procedural `RoomEnvironment` through PMREM at intensity 0.45 (no HDR file), a warm key from the front left, a cool fill from the front right, a rim from behind, and a low hemisphere light. Default r3f ACES tone mapping and sRGB output.
- Framing: from the eye midpoint, fov 22. Head and shoulders by default, `close=1` for the face.
- Query parameters: `model=female|male|both`, `viseme=<any morph name>`, `weight=0..1`, `close=1`, `grid=1` (with `visemes=a,b,c`), and `frame=360`. Buttons switch between rest, the main visemes, jawOpen, mouthSmileLeft and eyeBlinkLeft.
- Headless: `frameloop="demand"`, `dpr=1` and `preserveDrawingBuffer`. Each `<figure>` gets `data-ready="1"` once its model has drawn, and `window.__rocketbox` holds per-cell stats.
- Screenshots: headless Edge with SwiftShader, driven over CDP (`tools-scratch/scripts/rbshot.mjs`). The script waits for `data-ready` on every figure and then captures the page. Edge's plain `--screenshot --virtual-time-budget` did not wait for the loaded model: it captured only the background. The Browser pane was hidden, so requestAnimationFrame did not run there, and I used it only for JS inspection.

## Screenshots (`C:\dev\alterego\live\`)

| File | Content |
| --- | --- |
| `rocketbox-rest.png` | Both models at rest, head and shoulders |
| `rocketbox-face-close.png` | Both faces, close-up, rest |
| `rocketbox-face-close-aa.png` | Both faces, close-up, `viseme_aa` |
| `rocketbox-visemes-female.png` | Female close-up: rest, aa, O, E, FF, PP |
| `rocketbox-visemes-male.png` | Male close-up: rest, aa, O, E, FF, PP |
| `rocketbox-visemes-grid.png` | Both models, head and shoulders: rest, aa, O, E, FF, PP (12 canvases) |
| `rocketbox-phone360.png` | 360 px wide page, female, `viseme_aa` |

## How they look

- **Overall:** realistic, game-style business avatars from about 2015-2020 console-era assets. This is a different style from the toon avatar, not a cartoon. No broken materials, no missing textures, no pink or black surfaces, no inverted normals, and no scale or rotation problems.
- **Textures:** all present. The suit fabrics read well, with pinstripes on the female and a dark suit, white shirt and red tie on the male. The female necklace is visible. At 1024 px the faces are slightly soft in a full-face close-up, but they are fine at chat-panel sizes.
- **Skin:** a plausible base colour with baked shading. With roughness 1 and no subsurface scattering it looks matte, a little like plastic or powder, with no specular sheen. It is acceptable under the soft light. The female face is quite pale and evenly lit. The male has more texture detail (stubble shadow, nasolabial folds).
- **Hair:** the weakest part. The female hair is a low-poly helmet with a visibly faceted outline on top and a hard edge at the hairline. The male hair is better: the alpha-blended strands give a softer silhouette, but the top outline is still polygonal. No alpha-sorting artefacts were visible from the front.
- **Eyes:** good. The irises are textured (green-hazel for the female, brown for the male) and have a catch-light. Lashes and brows (the alpha material) render correctly. The female has a pinkish eyelid and eyeliner tint that looks slightly sore in the close-up. The eyes are fixed straight ahead, so a moving gaze needs `eyeLook*` or the eye bones.
- **Mouth shapes:**
  - `viseme_aa`: very clear on both. A wide open jaw shows the upper teeth, a lower lip, and a dark mouth interior with the tongue. The interior shading is a grey-to-dark gradient, and the tongue reads more grey than pink in this light.
  - `viseme_O`: clearly a rounded, smaller opening with the lips pushed forward.
  - `viseme_E`: lips parted and spread, teeth visible. Clear.
  - `viseme_FF`: lower lip tucked under the upper teeth, teeth showing. Visible in the close-up, subtle at head-and-shoulders size.
  - `viseme_PP`: lips pressed. Close to rest, as it should be; it reads as a firm closed mouth.
  - At head-and-shoulders and 360 px sizes, aa, O and E are easy to tell apart, while FF and PP are subtle. That is normal for these visemes.
- **Pose:** the bind pose is an A-pose, so the arms point down and out at about 45 degrees and the elbows show at the frame edges. A chat avatar needs the upper arms rotated down (`Bip01_L/R_UpperArm`) or tighter framing. There are no animations in the files, so idle motion, blinks (`eyeBlinkLeft/Right`) and head sway (`Head` / `Bip01_Neck` bones) have to come from code.
- **Seams:** a faint neckline seam where the head mesh meets the body is visible in the female close-up. You cannot see it at normal size.

## Checks

- `npm run lint`: 0 warnings. `npm test`: 19 files, 98 tests passing. `npm run build`: OK.
- Entry chunk `index-*.js`: 170.80 kB, **56.20 kB gzip** (56.19 kB before). No Rocketbox code is in `dist/assets`.
- Note: anything in `public/` is copied to `dist/`, so the two GLBs (1.8 MB) plus the license files ship in `dist/avatars/rocketbox/` even though no production code loads them yet.
