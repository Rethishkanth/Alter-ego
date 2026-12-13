# Phase 07 report
PY=C:/dev/alterego/venv/Scripts/python.exe
Approvals received: G-DL-STT yes / G-DL-TTS yes / G-DL-PIPER no

| ID | Status | Evidence | Deviation notes |
|---|---|---|---|
| P07-E01 | done | `grep -c "class FasterWhisperSTT\|class FakeSTT\|class DisabledSTT" backend/app/providers/stt.py` -> `3` | |
| P07-E02 | done | `grep -c "class KokoroTTS\|class PiperTTS\|class NullTTS\|class FakeTTS" backend/app/providers/tts.py` -> `4` | |
| P07-E03 | done | stt.py:79 `local_files_only=not self.allow_download`; stt.py:78 `device="cpu"` | |
| P07-E04 | done | `grep -rnE "^\s*(import|from) (whisper|torch|soundfile)\b" backend/app` -> no output | |
| P07-E05 | done | fetch_models.py:20 `KOKORO_FILES = ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin")` (2 names on one line; the URLs are built as `KOKORO_BASE/name`) | Both names are on a single line, so grep shows 1 line, not 2. |
| P07-E06 | done | backend/app/api/tts.py:32 `if msg is None or msg.role != "assistant":` | |
| P07-E07 | done | `test ! -e frontend/src/hooks/useSpeech.js` true; `grep -rn "useSpeech" frontend/src` -> no output | |
| P07-E08 | done | useMicRecorder.js:16 `MediaRecorder.isTypeSupported(mime)`; :66,:121,:131 `getTracks()` | |
| P07-E09 | done | useAudioPlayer.js:62,71 `speechSynthesis`; :34 `ctx.createAnalyser()`, :5/:8 `AnalyserNode` | |
| P07-E10 | done | MicButton.jsx:49 `aria-label={recording ? 'Stop recording' : 'Record a question'}` | |
| P07-E11 | done | `cd backend && $PY -m pytest -q tests/unit` -> `187 passed in 2.64s` | |
| P07-E12 | done | `cd backend && $PY -m pytest -q tests/integration/test_voice_routes.py` -> `11 passed in 1.81s` | |
| P07-E13 | done | `cd backend && $PY -m pytest -q` -> `317 passed in 37.84s`; `ruff check app tests scripts` -> All checks passed | |
| P07-E14 | done | `npm run lint` exit 0; `npm run test` -> `Test Files 6 passed (6) / Tests 17 passed (17)`; `npm run build` exit 0 | |
| P07-E15 | done | `$PY -m scripts.fetch_models --stt` -> `whisper ok model=base dir=C:\dev\alterego\models\whisper` | |
| P07-E16 | done | `--tts` -> `kokoro ok sha256=6e742170d309,bca610b8308e` (second run, verified against stored hashes; the first run's output line was cut by `tail` but files were downloaded, both HEAD 200). `backend/scripts/model_hashes.json` has `kokoro/kokoro-v1.0.int8.onnx` = 6e742170...06cb and `kokoro/voices-v1.0.bin` = bca610b8...7d | |
| P07-E17 | done | `$PY -m scripts.voice_bench` -> `tts_ms_first=5365`, `tts_ms_warm=1472` (target <5000 met), `wav_seconds=3.80` | |
| P07-E18 | done | same run -> `stt_ms=2499`, `roundtrip_ok=True` | |
| P07-E19 | done | `curl -o a.wav ... /v1/tts/<id>` -> `tts http=200 size=232492`; wave header check -> `24000 1 2` | |
| P07-E20 | done | `curl -X POST /v1/stt -F audio=@a.wav` -> `{"text":"You watched 32 coding videos, which is 21% of your total watch history.","duration_s":4.8426875,"language":"en"}` | Count 32 comes from the real LLM tagging (fixture tags give 39); unrelated to voice. |
| P07-E21 | done | `curl -s http://127.0.0.1:8000/readyz` (kokoro + faster_whisper) -> `{"db":"ok","embedder":"ok","llm":"ok","stt":"ok","tts":"ok"}`; `/v1/config` -> `"stt":{"engine":"faster_whisper","available":true},"tts":{"engine":"kokoro","voice":"af_heart","available":true}` | |
| P07-E22 | not done | Browser mic check not performed: no microphone/permission prompt can be driven from this environment. Covered only by Vitest hook tests (tracks stop on unmount, extension follows mime, <0.6 s ignored, auto-stop at max) and a clean production build. | Owner should try the mic flow and the "basic voice" badge (AE_TTS_ENGINE=null) manually. |

Global greps (README section 6, phases <= 07): G-01..G-14 (G-12..G-14 apply: legacy gone) all empty. G-15 (due phase 08) still hits `frontend/src/components/3d/Avatar.jsx:7` (readyplayer.me URL), expected.

LIVE run details: started uvicorn on 127.0.0.1:8000 with `AE_TTS_ENGINE=kokoro AE_STT_ENGINE=faster_whisper`, created a session, uploaded `test_data/watch-history.json` (job ready), asked "How many coding videos did I watch?", fetched TTS for the assistant message, transcribed it back. Afterwards: session deleted via `DELETE /v1/sessions/me` (204), `a.wav` removed, uvicorn process tree (PIDs 18052/35560/34364, all mine) stopped.

## Measured latencies (tts_ms_first, tts_ms_warm, stt_ms)
tts_ms_first=5365, tts_ms_warm=1472, stt_ms=2499 (wav_seconds=3.80, roundtrip_ok=True). Whisper `base` int8, Kokoro int8, CPU.

## Files changed (created / modified / deleted)
Created (backend): `app/providers/stt.py`, `app/providers/tts.py`, `app/api/stt.py`, `app/api/tts.py`, `app/api/config.py`, `scripts/voice_bench.py`, `scripts/model_hashes.json`, `tests/unit/test_audio_validation.py`, `test_wav_encoding.py`, `test_tts_cache.py`, `test_tts_split.py`, `test_null_tts.py`, `tests/integration/test_voice_routes.py`.
Modified (backend): `app/core/config.py` (STT/TTS settings), `app/core/errors.py` (4 errors), `app/core/container.py` (stt/tts/tts_cache, state helpers), `app/main.py` (routers, warm-up), `app/api/chat.py` (`tts_available`), `app/api/health.py` (`stt`/`tts` in readyz), `scripts/fetch_models.py` (--stt/--tts/--piper), `.env.app.example`, `requirements.txt` (+`faster-whisper==1.2.1`, `kokoro-onnx==0.6.1`), `tests/integration/conftest.py` (test settings: `STT_ENGINE="fake"`, `TTS_ENGINE="null"`).
Created (frontend): `src/hooks/useMicRecorder.js` + `.test.jsx`, `src/hooks/useAudioPlayer.js` + `.test.jsx`, `src/hooks/useConfig.js`, `src/components/chat/MicButton.jsx`.
Modified (frontend): `src/api/client.js` (shared `call()`, new `requestBinary`), `src/api/endpoints.js` (`getConfig`, `transcribeAudio`), `src/hooks/useChat.js` (send returns the assistant message, keeps `ttsAvailable`), `src/components/chat/{Composer,MessageBubble,MessageList}.jsx`, `src/pages/ChatPage.jsx`.
Deleted: `frontend/src/hooks/useSpeech.js`.
Installed into venv: faster-whisper 1.2.1, kokoro-onnx 0.6.1 (+ ctranslate2 4.9.3, av 18.1.1, espeakng-loader, phonemizer, joblib, attrs, cloudpickle, dlinfo). Models in `C:/dev/alterego/models/{whisper,kokoro}`. No Piper install.

## Decisions made during the phase
- Pinned only the two named packages in requirements.txt; transitive ones left unpinned.
- Integration test settings use fake STT and null TTS so default-engine tests never touch real model files (keeps existing `tts_available is False` assertion in test_chat valid); voice tests swap `container.stt/tts` per test.
- `/readyz` and `/v1/config` states: Null/Disabled -> `disabled`; Fake -> `ok`; real engines -> `ok`/`not_loaded`/`unavailable` from load state and warm-up result. `tts_available` = state in (ok, not_loaded).
- `GET /v1/tts/{id}` with a non-UUID id returns 404 NOT_FOUND; `POST /v1/stt` requires `X-Session-Id` like other routes; `GET /v1/config` is public.
- model_hashes.json keys are `kokoro/<file>` and `piper/<file>`.
- `useMicRecorder({maxSeconds, onRecorded})`: sets `transcribing` while the awaited `onRecorded` runs. MicButton is hidden until `/v1/config` loads and reports `stt.available`.
- Auto-play: replies from a mic transcript always play; typed replies play only if the "Speak replies" checkbox is on. Sending, suggestion picks and starting a recording call `player.stop()`.
- `client.js` was refactored into a shared `call()` used by `request` and `requestBinary` (existing tests unchanged and passing). `requestBinary` default timeout 60 s.
- `PiperTTS` written against piper-tts 1.3 API (`AudioChunk.audio_int16_bytes`) but untested (not installed, gate not approved).
- Accidentally ran `git rm --cached` on useSpeech.js, immediately reverted with `git restore --staged`; index is as before (file shows ` D`).

## Blockers / questions for the owner
- P07-E22 needs a manual browser run with a real microphone.
- Whisper cache warns about symlinks on Windows (Developer Mode off); harmless, uses more disk.
- G-15 hit in Avatar.jsx is for phase 08.
