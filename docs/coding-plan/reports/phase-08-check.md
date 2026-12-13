# Phase 08 check
Checked: 2026-12-13, started 21:51 IST; PY=C:/dev/alterego/venv/Scripts/python.exe; Docker DB: up (container alterego-db, pgvector/pgvector:pg17, healthy, 127.0.0.1:5433; not used by phase-08 checks, nothing started or stopped)
Approvals in report: G-AVATAR yes
Summary: PASS 29 (14 Expected Outcome items + 15 global greps), PASS-EVIDENCE 1, FAIL 0, UNVERIFIABLE 0, UNVERIFIED-LIVE 1, N/A-GATED 0
Verdict: PHASE PASSED (zero FAIL)

## Expected Outcome
| ID | Label | Grade | What I ran or read | Actual result (short) | Report claimed | Note |
|---|---|---|---|---|---|---|
| P08-E01 | STATIC | PASS | grep -cE for the three-vrm and three pin patterns in frontend/package.json | 1 and 1; "@pixiv/three-vrm": "3.6.1", "three": "0.187.0", no caret or tilde | 1 and 1 | |
| P08-E02 | STATIC | PASS | grep -oE for the three version in frontend/package.json | "three": "0.187.0" (minor 187, so at least 159) | 0.187.0 | |
| P08-E03 | TEST | PASS (note) | npm ls three (exit code checked); grep for invalid or UNMET in its output; read-only npm view for three-vrm 3.6.1, drei 9.122.0, fiber 8.18.0 peers | Exit 0; 0 invalid or UNMET lines. three 0.187.0 is deduped everywhere except drei > stats-gl@2.4.2 > three@0.170.0 (a nested copy). npm view: three-vrm and drei peer three >=0.137, fiber peer >=0.133, latest three 0.187.0 | Same; nested stats-gl copy disclosed | Deviation (a). Literal "one version" is not met, only by stats-gl's own pinned three ^0.170.0 (transitive, not a peer conflict; npm cannot dedupe it without a forced override). Accepted, see owner section. |
| P08-E04 | STATIC | PASS | G-15 grep over frontend/src and frontend/package.json | no output | no output | |
| P08-E05 | STATIC | PASS | grep for Environment, models.readyplayer, https:// in frontend/src/avatar | no output | no output | No CDN assets. |
| P08-E06 | STATIC | PASS | grep -n VRMLoaderPlugin and deepDispose in AvatarModel.jsx | VRMLoaderPlugin at lines 4 and 9; deepDispose at line 18 | AvatarModel.jsx:4, :9, :18 | Matches. |
| P08-E07 | STATIC | PASS | grep -c for aa/ih/ou/ee/oh/blinkLeft/blinkRight in avatar.config.js; read the file | 2 (count of lines); visemeMap covers aa, ih, ou, ee, oh, blinkL to blinkLeft, blinkR to blinkRight | 2 | avatar.config.test passes in E10. |
| P08-E08 | STATIC | PASS | ls of all six Delete-list paths (4 files plus the 3d and utils directories) | all "No such file or directory" | deleted as listed | |
| P08-E09 | STATIC | PASS | grep -n "lazy(" frontend/src/pages/ChatPage.jsx | line 14: const AvatarStage = lazy(() => import('../avatar/AvatarStage.jsx')); used inside Suspense (line 49) | ChatPage.jsx:14 | Player props (analyser, playing, source) passed at line 52. |
| P08-E10 | TEST | PASS | npm run test | Test Files 9 passed (9); Tests 25 passed (25); includes visemes.test.js (5), avatar.config.test.js (1), useAvatarFile.test.jsx (2) | 9 files, 25 tests | Test names match P08-T04. |
| P08-E11 | TEST | PASS | npm run lint; npm run build | lint exit 0, no warnings; build exit 0, built in 5.60s, chunk-size warning only | exit 0; built in 5.88s | Re-run, see owner section on hash and timing. |
| P08-E12 | TEST | PASS | grep -l VRMLoaderPlugin dist/assets/index-*.js | no output | no output | three-vrm not in the entry chunk. |
| P08-E13 | TEST | PASS | grep -l VRMLoaderPlugin dist/assets/*.js | dist/assets/AvatarStage-BW2X8JmS.js (1,094.41 kB, gzip 289.45 kB) | AvatarStage-CdKmPhJS.js, 1,094 kB, gzip 289 kB | Same size; hash differs on my rebuild. Non-entry chunk: PASS. |
| P08-E14 | STATIC | PASS (CLAIM MISMATCH) | grep -n for __alteregoLipSync and import.meta.env.DEV in LipSyncDriver.jsx | __alteregoLipSync set at line 26 and deleted at line 28; import.meta.env.DEV at lines 26 and 28 | "LipSyncDriver.jsx:24" and cleanup "line 26" | Item satisfied (debug hook dev-only). The report's line numbers are stale; the file was last modified 21:49, before the report at 21:50. |
| P08-E15 | LIVE | PASS-EVIDENCE | Dev server on 127.0.0.1:3000 and backend on 127.0.0.1:8000 do not answer a GET, so not re-run. Read the pasted evidence and checked the code path. Checked twin.vrm is present, 1,688,906 bytes | Pasted: /chat page text begins with the caption; screenshot shows the SVG poster. Code: AvatarPoster default caption is "Add your avatar at frontend/public/avatars/twin.vrm"; useAvatarFile treats a missing file or text/html response as missing | Same (written observation) | Deviation (c) is needed for this to work under the Vite dev server. |
| P08-E16 | LIVE [GATED: G-AVATAR] | UNVERIFIED-LIVE | Servers not up, so judged from pasted values. Read the blink code (LipSyncDriver.jsx blink scheduling; AvatarModel.jsx setBlink). Confirmed the owner-supplied file is the Blob CC0 VRM by size and bytes | Pasted: maxAaDuringPlayback 0.4598 (above 0.2, met); maxAaWhileSilent 0 (below 0.05, met). Blink not captured (not evidenced) | Same; blink not visually confirmed | Mouth thresholds met on evidence. "avatar blinks" is not evidenced, so the item stays UNVERIFIED-LIVE for that part. maxAaWhileSilent ignores the first 30 frames after playback (deviation d). |

## Global greps
| G-id | Grade | Output (first lines if any) |
|---|---|---|
| G-01 | PASS | no output |
| G-02 | PASS | no output |
| G-03 | PASS | no output |
| G-04 | PASS | no output |
| G-05 | PASS | no output |
| G-06 | PASS | no output |
| G-07 | PASS | no output (backend/alembic.ini and docker-compose.yml exist) |
| G-08 | PASS | no output |
| G-09 | PASS | no output |
| G-10 | PASS | no output |
| G-11 | PASS | no output |
| G-12 | PASS | no output (legacy backend files are deleted; grep is clean) |
| G-13 | PASS | no output |
| G-14 | PASS | no output |
| G-15 | PASS | no output |

## Scope
- Deletions outside the Delete lists: none. Every deleted path maps to a Delete list: phase 05 (frontend legacy: hooks, services, config, UploadPage, AnalysisPage, AutopsyPage, BiasChart, DriftScore, IdentityCard, FileUpload, InsightCard, LoadingSpinner); phase 06 (backend legacy directories, backend/.env.example, extension/, backend/create_db_script.py, backend/mock_data/watch-history.json); phase 07 (frontend/src/hooks/useSpeech.js); phase 08 (AvatarScene.jsx, 3d/Avatar.jsx, utils/LipSyncController.js, AvatarPlaceholder.jsx, all absent).
- Do-not-touch warnings: none. backend/, frontend/src/api/ and frontend/src/hooks/useAudioPlayer.js have modification times before the phase-07 report (21:39). Nothing under backend/ is newer than that report. (git cannot isolate this: backend/ is untracked.)
- Staged files: none (git diff --cached is empty). backend/.env and backend/logs exist (existence test only, not opened).
- Report completeness: problems. All 16 Expected Outcome rows are present, and the PY= and Approvals received lines exist. P08-E14 line numbers are wrong (report 24 and 26; actual 26 and 28).

## FAIL details for the implementer
None. Non-blocking fixes:
1. P08-E14 in phase-08-report.md: correct the line numbers to LipSyncDriver.jsx:26 (set) and line 28 (cleanup).
2. P08-E16 blink: the code path exists, but no evidence was pasted. A future live capture (or a pasted blink frame or a logged setBlink value) would close it.

## For the owner
- Verdict: PASSED, zero FAIL. Counts: 14 Expected Outcome PASS, 1 PASS-EVIDENCE (E15), 1 UNVERIFIED-LIVE (E16), 15 global greps PASS.
- Open item: E16 blink was not seen. The mouth numbers meet the thresholds (0.4598 > 0.2; 0 < 0.05). Please confirm a blink by eye on the next live run.
- Deviation (a), nested three 0.170.0 under drei > stats-gl: accepted. It is a transitive dependency with its own pin. Forcing it to 0.187.0 would need an npm override that puts stats-gl outside its declared range; I would not do that without testing.
- Deviation (b), framing.face changed to pos [0,1.45,1.7], target [0,1.35,0]: accepted. These are config values, not an Expected Outcome item. Confirm the framing looks right on the next live view.
- Deviation (c), useAvatarFile treats a text/html HEAD response as missing: accepted and needed. Vite answers unknown paths with index.html at status 200, so without this the poster never appears in dev.
- Deviation (d), debug silent metric ignores 30 frames after playback: accepted with a caveat. It removes only the release ramp. A mouth stuck open during the first 0.5 s after playback would not appear in maxAaWhileSilent.
- Deviation (e), blink not visually confirmed: same as E16 above. Not a FAIL under the LIVE rules, but it is the one open gap.
- The avatar file is the Blob CC0 VRM (VRM 0.x, no VRMC_vrm extension), not the VRM 1.0 the plan assumed. LICENSE-AVATAR.txt records the CC0 licence and source. three-vrm converts the 0.x preset names, so the visemeMap works. A VRM 1.0 file at the same path would also work.
- Build evidence: my rebuild produced AvatarStage-BW2X8JmS.js instead of the report's CdKmPhJS hash (same 1,094 kB, 289 kB gzip). avatar.config.js (21:48) and LipSyncDriver.jsx (21:49) were edited shortly before the report (21:50), so the report's build and lint evidence may predate those edits. My re-run after them passes lint, test and build.
- The whole tree is uncommitted (phases 00 to 08). Nothing is staged, so the phase-08 diff can only be isolated by timestamps, not by git.
