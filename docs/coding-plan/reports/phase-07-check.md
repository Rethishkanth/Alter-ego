# Phase 07 check
Checked: 2026-12-13 from 21:39 IST; PY=C:/dev/alterego/venv/Scripts/python.exe; Docker DB: up (container alterego-db, pgvector/pgvector:pg17, healthy, 127.0.0.1:5433; `docker compose up -d db` returned a name conflict, harmless, nothing started)
Approvals in report: G-DL-STT yes / G-DL-TTS yes / G-DL-PIPER no
Summary: PASS 17, PASS-EVIDENCE 4, FAIL 0, UNVERIFIABLE 0, UNVERIFIED-LIVE 1, N/A-GATED 0
Verdict: PHASE PASSED (zero FAIL)

## Expected Outcome
| ID | Label | Grade | What I ran or read | Actual result (short) | Report claimed | Note |
|---|---|---|---|---|---|---|
| P07-E01 | STATIC | PASS | `grep -c` class names in `backend/app/providers/stt.py` | 3 | 3 | |
| P07-E02 | STATIC | PASS | `grep -c` class names in `backend/app/providers/tts.py` | 4 | 4 | |
| P07-E03 | STATIC | PASS | `grep -n local_files_only` and `grep -n device="cpu"` in stt.py | stt.py:79 and stt.py:78 | stt.py:79, stt.py:78 | |
| P07-E04 | STATIC | PASS | `grep -rnE "^\s*(import\|from) (whisper\|torch\|soundfile)\b" backend/app` | no output | no output | |
| P07-E05 | STATIC | PASS | `grep -n` both Kokoro filenames in `backend/scripts/fetch_models.py` | 1 line (line 20) holds both names; `grep -o ... \| wc -l` gives 2 | 1 line, both names on one line | Intent met (both names present). PLAN COMMAND FIXED: the expectation "two or more lines" cannot match a single-line tuple. Corrected check: `grep -o "kokoro-v1.0.int8.onnx\|voices-v1.0.bin" backend/scripts/fetch_models.py \| wc -l`, expect `2` (ran: 2). |
| P07-E06 | STATIC | PASS | `grep -n role` in `backend/app/api/tts.py` | tts.py:32 `msg.role != "assistant"` | tts.py:32 | |
| P07-E07 | STATIC | PASS | `test ! -e` useSpeech.js; `grep -rn useSpeech frontend/src` | file absent; grep no output | same | |
| P07-E08 | STATIC | PASS | `grep -n isTypeSupported` and `getTracks` in useMicRecorder.js | line 16; lines 66, 121, 131 | useMicRecorder.js:16; :66, :121, :131 | |
| P07-E09 | STATIC | PASS | `grep -n speechSynthesis` and `createAnalyser\|AnalyserNode` in useAudioPlayer.js | speechSynthesis lines 62, 71; createAnalyser line 34 | same | |
| P07-E10 | STATIC | PASS | `grep -rn aria-label` in MicButton.jsx | line 49 `aria-label={recording ? 'Stop recording' : 'Record a question'}` | MicButton.jsx:49 | |
| P07-E11 | TEST | PASS | `cd backend && pytest -q tests/unit` | exit 0, `187 passed in 2.66s` | 187 passed | |
| P07-E12 | TEST | PASS | `cd backend && pytest -q tests/integration/test_voice_routes.py` | exit 0, `11 passed` | 11 passed | |
| P07-E13 | TEST | PASS | `cd backend && pytest -q` (full) | exit 0, `317 passed in 36.67s`; `ruff check app tests scripts` All checks passed | 317 passed; ruff passed | |
| P07-E14 | TEST | PASS | `npm run lint && npm run test && npm run build` in frontend | all exit 0; Vitest 6 files, 17 tests passed | same | |
| P07-E15 | LIVE [G-DL-STT] | PASS | Re-ran `"$PY" -m scripts.fetch_models --stt` with `HF_HUB_OFFLINE=1` (cache only, no download) | exit 0, `whisper ok model=base dir=C:\dev\alterego\models\whisper` | same line | |
| P07-E16 | LIVE [G-DL-TTS] | PASS-EVIDENCE | Not re-run (it would re-download both files). Computed SHA-256 of the two files in `C:/dev/alterego/models/kokoro`; read key names of `backend/scripts/model_hashes.json` | Hashes start `6e742170d309` and `bca610b8308e`, equal to the stored `kokoro/kokoro-v1.0.int8.onnx` and `kokoro/voices-v1.0.bin` entries; two Kokoro entries present | `kokoro ok sha256=6e742170d309,bca610b8308e` (second run) | The first run's output line was lost to `tail`; the second run's line is pasted. |
| P07-E17 | LIVE [G-DL-TTS] | PASS | Re-ran `"$PY" -m scripts.voice_bench` with `HF_HUB_OFFLINE=1` | `tts_ms_first=2632`, `tts_ms_warm=1627`, `wav_seconds=3.80` | `tts_ms_warm=1472`, first 5365, wav 3.80 | CLAIM MISMATCH on timing values only (run-to-run variance). Target `n < 5000` met both times. |
| P07-E18 | LIVE [G-DL-STT] | PASS | Same re-run | `stt_ms=2165`, `roundtrip_ok=True` | `stt_ms=2499`, `roundtrip_ok=True` | CLAIM MISMATCH on timing value only; round-trip result matches. |
| P07-E19 | LIVE [G-DL-TTS] | PASS-EVIDENCE | No server on 127.0.0.1:8000, so the curl step could not be re-run. Surrogate: built `KokoroTTS` via `build_tts`, synthesized a sentence, parsed the WAV in memory (nothing written to disk) | `24000 1 2`, RIFF header | Pasted: `tts http=200 size=232492`, `24000 1 2` | Endpoint-level header is from pasted evidence; the provider-level check agrees. |
| P07-E20 | LIVE [G-DL-STT] | PASS-EVIDENCE | No server; judged from the pasted `/v1/stt` response | JSON with `"text"` containing `coding` (pasted) | same | Count "32 coding videos" differs from fixture ground truth 39. It is an LLM-tagging answer, not a voice defect; not graded here. |
| P07-E21 | LIVE | PASS-EVIDENCE | `curl -s -m 5 http://127.0.0.1:8000/readyz` now: connection refused (exit 7), so not re-run; judged from pasted output | Pasted: `{"db":"ok","embedder":"ok","llm":"ok","stt":"ok","tts":"ok"}` | same, plus `/v1/config` stt/tts fields | |
| P07-E22 | LIVE | UNVERIFIED-LIVE | Not runnable here (no microphone, no browser session) | not done | not done (stated) | Expected per orchestrator note. Owner to run the mic flow and check the "basic voice" badge with `AE_TTS_ENGINE=null`. |

## Global greps
| G-id | Grade | Output (first lines if any) |
|---|---|---|
| G-01 | PASS | (empty) |
| G-02 | PASS | (empty) |
| G-03 | PASS | (empty) |
| G-04 | PASS | (empty) |
| G-05 | PASS | (empty) |
| G-06 | PASS | (empty) |
| G-07 | PASS | (empty); `docker-compose.yml` exists, so no missing-file error |
| G-08 | PASS | (empty) |
| G-09 | PASS | (empty) |
| G-10 | PASS | (empty) |
| G-11 | PASS | (empty) |
| G-12 | PASS | (empty); legacy files are deleted |
| G-13 | PASS | (empty) |
| G-14 | PASS | (empty) |
| G-15 (due phase 08, run for info) | NOTE (not due) | `frontend/src/components/3d/Avatar.jsx:7` readyplayer.me URL; expected until phase 08, not a FAIL |

## Scope
- Deletions outside the Delete lists: none. Every ` D` path maps to a list: P05 frontend list (BiasChart, DriftScore, FileUpload, IdentityCard, InsightCard, LoadingSpinner, config/*, useAnalysisStatus, useAvatar, useWebSocket, AnalysisPage, AutopsyPage, UploadPage, services/*); P06 T02 (legacy backend dirs and files, `backend/.env.example`); P06 T04 (`extension/`, `create_db_script.py`, `mock_data/watch-history.json`); P07 (`frontend/src/hooks/useSpeech.js`). `git diff --cached --name-only` is empty.
- Do-not-touch warnings: none in the phase 07 window. Files modified after the phase-06 check (21:20) are exactly the paths in the report's "Files changed" list (checked by mtime, nothing extra). `backend/app/services/chat/*` mtimes are 17:59 to 18:59 (untouched). `frontend/public/avatars` is absent. `Avatar.jsx`, `AvatarScene.jsx`, `LipSyncController.js` carry uncommitted changes, but their mtime (18:49) predates phase 07, so not a warning.
- Other: `backend/.env` and `backend/logs/` exist (exist-test only; file not opened). `backend/.env.app` absent (optional). `a.wav` removed. Piper: `piper-tts` not installed (`pip show` finds nothing), not in `backend/requirements.txt`; `PiperTTS` imports `piper` only inside a function (tts.py:170). Pinned in requirements: `faster-whisper==1.2.1`, `kokoro-onnx==0.6.1`.
- Report completeness: ok. All 22 Expected Outcome IDs have rows; `PY=` and `Approvals received` lines present; Files changed, latencies, decisions and blockers sections present.

## FAIL details for the implementer
None. Zero FAIL.

## For the owner
- P07-E22 (UNVERIFIED-LIVE): run the browser mic check yourself: mic permission prompt, countdown, transcript bubble, audio reply, interruption, and the "basic voice" badge with `AE_TTS_ENGINE=null`.
- P07-E05: the plan's expected output ("two or more lines") cannot match the current single-line tuple. The corrected check (count of occurrences, expect 2) passes. Consider updating `phase-07-voice.md`.
- P07-E17/E18: re-run timings differ from the report (warm TTS 1627 ms vs 1472 ms; STT 2165 ms vs 2499 ms). Both still meet the target.
- P07-E20: the transcript says 32 coding videos; the fixture's programming count is 39. This is a tagging-quality question for phase 04, not a voice failure.
- Docker: the `alterego-db` container is running and healthy, but `docker compose ps` does not list it (it was created outside this compose project). The name-conflict message from `up -d db` is harmless.
- Frontend build output `frontend/dist` exists and is gitignored.
- Phase 06 gate approvals (G-DEL-LEGACY, G-DEL-EXTRA) were not checked here; the deletions only matched the lists.
