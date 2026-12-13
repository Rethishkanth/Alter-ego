# Phase 07: Voice (local STT and TTS) end to end

## Goal

Speak to the twin and hear it answer, fully local on CPU:

- STT: `POST /v1/stt` with faster-whisper `base` (int8, CPU). No ffmpeg needed (PyAV decodes).
- TTS: `GET /v1/tts/{message_id}` with Kokoro int8 (kokoro-onnx). Piper is an optional fallback engine (decision D3); `null` engine makes the browser voice take over.
- Frontend: a microphone recorder with limits and cleanup, an audio player with interruption and an analyser node (used by phase 08 lip-sync), browser `speechSynthesis` only as the last fallback with a visible "basic voice" badge.

Fixes R5, F-15, F-22..F-26, B-12, B-22, B-36, B-40.

## Prerequisites

- Phase 06 checker verdict has zero FAIL (or only N/A-GATED).
- For LIVE items: `APPROVED: G-DL-STT` and/or `APPROVED: G-DL-TTS` (and optionally `APPROVED: G-DL-PIPER`).

## Safety rules for this phase

S1-S11. Downloads only via `scripts/fetch_models.py` and only for approved sub-gates, from the URLs named here. Audio uploads are never written to disk outside a `tempfile` that is deleted in `finally` (prefer in-memory `BytesIO`). Never log transcripts or answer text. TTS only speaks text the server generated (assistant messages of the caller's session).

## Dependencies

Add to `$PY` and pin in `backend/requirements.txt` (or `requirements-app.txt` if G-DEP-RM was not approved): `faster-whisper`, `kokoro-onnx`. Check disk first. Optional, only with `APPROVED: G-DL-PIPER`: `piper-tts` (GPL-3.0 engine; do not add to the requirements file, document it in the report instead).
Remove: none.
Frontend: none.

## Model needed

Tests: `FakeSTT`, `FakeTTS`, `NullTTS` (no downloads). LIVE: faster-whisper `base`, Kokoro int8 + voices.

---

## Task cards

### P07-T01 Settings additions

`STT_ENGINE: Literal["faster_whisper", "fake", "disabled"] = "faster_whisper"`, `STT_MODEL = "base"`, `STT_COMPUTE_TYPE = "int8"`, `STT_THREADS = 4`, `STT_BEAM_SIZE = 1`, `MAX_AUDIO_S = 30`, `MAX_AUDIO_BYTES = 2_000_000`, `TTS_ENGINE: Literal["kokoro", "piper", "null", "fake"] = "kokoro"`, `TTS_VOICE = "af_heart"` (decision D16), `TTS_SPEED = 1.0`, `TTS_CACHE_SIZE = 64`, `PIPER_VOICE = "en_US-lessac-medium"`. Add to `.env.app.example`. Add errors: `STTUnavailable` (503 `STT_UNAVAILABLE`), `NoSpeech` (422 `NO_SPEECH`), `InvalidAudio` (400 `INVALID_AUDIO`), `TTSUnavailable` (503 `TTS_UNAVAILABLE`).

### P07-T02 STT provider: `backend/app/providers/stt.py`

```python
@dataclass(frozen=True)
class Transcript: text: str; duration_s: float; language: str | None

class STT(Protocol):
    name: str
    async def transcribe(self, audio: bytes, mime: str) -> Transcript: ...

class FasterWhisperSTT:   # lazy WhisperModel(STT_MODEL, device="cpu", compute_type=STT_COMPUTE_TYPE, cpu_threads=STT_THREADS,
                          #   download_root=str(MODELS_DIR / "whisper"), local_files_only=not ALLOW_MODEL_DOWNLOAD), loaded under a lock
    def load(self) -> None: ...
class FakeSTT:            # returns Transcript("how many coding videos did I watch", 2.0, "en")
class DisabledSTT:        # raises STTUnavailable
```

`FasterWhisperSTT.transcribe`: runs in `asyncio.to_thread`: `segments, info = model.transcribe(io.BytesIO(audio), beam_size=STT_BEAM_SIZE, vad_filter=True)`; join segment texts, strip; `info.duration > MAX_AUDIO_S + 0.5` -> `InvalidAudio`; empty text -> `NoSpeech`; load failure -> `STTUnavailable`. One `asyncio.Semaphore(1)` serialises calls.

`validate_audio(data: bytes, s) -> str` (pure, returns the detected kind): `len > MAX_AUDIO_BYTES` -> `TooLarge`; magic bytes: WebM/Matroska `1A 45 DF A3`, Ogg `OggS`, MP4 `ftyp` at offset 4, WAV `RIFF....WAVE`, MP3 `ID3` or a frame sync `FF Fx`; anything else -> `InvalidAudio`. The client-provided MIME/filename is ignored.

### P07-T03 TTS provider: `backend/app/providers/tts.py`

```python
class TTS(Protocol):
    name: str          # "kokoro" | "piper" | "null" | "fake"
    voice: str
    async def synthesize(self, text: str) -> bytes: ...     # WAV bytes, 16-bit PCM mono

class KokoroTTS:   # kokoro_onnx.Kokoro(str(MODELS_DIR/"kokoro"/"kokoro-v1.0.int8.onnx"), str(MODELS_DIR/"kokoro"/"voices-v1.0.bin")), lazy, locked
class PiperTTS:    # imports piper only inside load(); voice files under MODELS_DIR/"piper"
class NullTTS:     # raises TTSUnavailable
class FakeTTS:     # returns a valid 0.2 s silent WAV at 24000 Hz
```

- `split_sentences(text, max_chars=400) -> list[str]`; synthesize each chunk (`kokoro.create(chunk, voice=TTS_VOICE, speed=TTS_SPEED, lang="en-us")` returns `(samples, sample_rate)`), concatenate, encode with stdlib `wave` (`encode_wav(samples: np.ndarray, sample_rate: int) -> bytes`, float -1..1 clipped to int16).
- In `asyncio.to_thread`, serialised by `asyncio.Semaphore(1)`.
- `TTSCache`: `OrderedDict` LRU of `TTS_CACHE_SIZE` entries keyed `sha256(f"{engine}|{voice}|{speed}|{text}")` (narrow, justified cache: replay button).

### P07-T04 Routes

- `backend/app/api/stt.py`: `POST /v1/stt` multipart field `audio`; read at most `MAX_AUDIO_BYTES + 1` bytes; `validate_audio`; `container.stt.transcribe` -> `{"text", "duration_s", "language"}`.
- `backend/app/api/tts.py`: `GET /v1/tts/{message_id}` -> 404 unless the message exists, belongs to the caller's session and has `role == "assistant"`; returns `Response(wav, media_type="audio/wav", headers={"Cache-Control": "private, max-age=3600"})`; engine errors -> 503 `TTS_UNAVAILABLE`.
- `backend/app/api/config.py`: `GET /v1/config` -> `{"max_upload_mb", "max_audio_s", "llm": {"model"}, "stt": {"engine", "available"}, "tts": {"engine", "voice", "available"}}` (`available` from warm-up state).
- `POST /v1/chat` response field `tts_available` = TTS engine not `null` and its warm-up did not fail.
- `/readyz` adds `"stt"` and `"tts"`: `ok|not_loaded|unavailable|disabled`.
- Container builds STT/TTS from settings; lifespan warm-up loads STT and synthesizes the word "Hi" once (background, non-blocking).

### P07-T05 Fetch script flags: `backend/scripts/fetch_models.py`

- `--stt` [GATED: G-DL-STT]: construct `FasterWhisperSTT` with downloads allowed and call `load()`; print `whisper ok model=base dir=<dir>`.
- `--tts` [GATED: G-DL-TTS]: `HEAD` then download `https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx` and `.../voices-v1.0.bin` into `MODELS_DIR/kokoro/`; compute SHA-256; if `backend/scripts/model_hashes.json` has an entry, verify and abort on mismatch, else write the entry; print `kokoro ok sha256=<first 12 hex of each>`. If either URL does not answer 200 to `HEAD`, stop and report (do not search for other sources).
- `--piper` [GATED: G-DL-PIPER]: download voice `en_US-lessac-medium` (`.onnx` + `.onnx.json`) from the `rhasspy/piper-voices` Hugging Face repo into `MODELS_DIR/piper/`, record SHA-256 the same way.

### P07-T06 Voice benchmark: `backend/scripts/voice_bench.py` (LIVE)

`"$PY" -m scripts.voice_bench` synthesizes the fixed sentence pair "You watched thirty nine coding videos. That's about a quarter of everything." three times (prints `tts_ms_first=`, `tts_ms_warm=`, `wav_seconds=`), then transcribes the produced WAV with the STT provider (prints `stt_ms=` and `roundtrip_ok=<bool>` where ok means the transcript contains `coding`).

### P07-T07 Frontend: microphone recorder `frontend/src/hooks/useMicRecorder.js`

- `getUserMedia({audio: {echoCancellation: true, noiseSuppression: true, channelCount: 1}})`.
- MIME order via `MediaRecorder.isTypeSupported`: `audio/webm;codecs=opus`, `audio/ogg;codecs=opus`, `audio/mp4`; filename extension follows the MIME (`recording.webm` / `.ogg` / `.m4a`) (F-25).
- `timeslice` 250 ms; auto-stop at `config.max_audio_s` (30) with `secondsLeft` state; recordings shorter than 0.6 s are ignored; level meter from an `AnalyserNode`.
- Always stop every track in `onstop`, `onerror`, on unmount and on double start (F-24).
- Calls `onRecorded(blob, filename)` directly when stopped (no effect depending on loading state; fixes F-15).
- Returns `{state: "idle"|"requesting"|"recording"|"transcribing", level, secondsLeft, error, start, stop}`.

### P07-T08 Frontend: audio player `frontend/src/hooks/useAudioPlayer.js`

- Extend `src/api/client.js` with `requestBinary(method, path, opts) -> ArrayBuffer` (same headers and error parsing).
- One `AudioContext`, created or resumed on the first user gesture (autoplay policy).
- `play(messageId, text)`: abort any pending fetch and stop current playback; `requestBinary("GET", "/v1/tts/" + encodeURIComponent(messageId))` -> `decodeAudioData` -> `AudioBufferSourceNode` -> `AnalyserNode` (`fftSize` 1024) -> destination. Expose `analyser`, `playing`, `messageId`, `source: "server"|"browser"|null`.
- Fallback when the server answers `TTS_UNAVAILABLE` or `config.tts.available` is false: `speechSynthesis.speak(new SpeechSynthesisUtterance(text))` with `source = "browser"`; never speak empty or undefined text (F-23).
- `stop()`: stops the source, cancels `speechSynthesis`, aborts fetches. Starting a recording or sending a message calls `stop()`.

### P07-T09 Frontend: chat wiring

- `components/chat/MicButton.jsx` (hidden when `config.stt.available` is false; `aria-label` "Record a question" / "Stop recording"; level meter; countdown).
- After a recording: `POST /v1/stt` (timeout 20000), show the transcript as the user's message and send it through `useChat`; errors `NO_SPEECH` -> "Didn't catch that, try again or type"; `STT_UNAVAILABLE` -> "Voice input is off; type instead".
- Assistant replies auto-play when the user's last message came from the mic (voice mode) or when "Speak replies" is toggled on; every assistant bubble gets a Replay button (`aria-label` "Play reply"); a "basic voice" badge appears when `source === "browser"`.
- Delete `frontend/src/hooks/useSpeech.js`.

### P07-T10 Tests

Backend unit: `test_audio_validation.py` (`test_accepts_webm_ogg_mp4_wav_mp3_magic`, `test_rejects_unknown_magic`, `test_too_large`), `test_wav_encoding.py` (`test_wav_header_and_rate`), `test_tts_cache.py` (`test_lru_eviction`, `test_cache_key_includes_voice_and_text`), `test_tts_split.py` (`test_split_sentences_max_400`), `test_null_tts_raises`.

Backend integration (marked `db`): `test_voice_routes.py`:
`test_stt_fake_ok` (WAV bytes -> 200 with the fake text), `test_stt_invalid_magic_400`, `test_stt_too_large_413`, `test_stt_disabled_503`, `test_stt_no_speech_422` (a fake that raises `NoSpeech`), `test_tts_fake_ok_wav` (assistant message -> 200 `audio/wav`, body starts with `RIFF`), `test_tts_user_message_404`, `test_tts_other_session_404`, `test_tts_null_503`, `test_config_route_fields`, `test_chat_tts_available_flag` (fake TTS -> `true`, null -> `false`).

Frontend (Vitest): `src/hooks/useMicRecorder.test.jsx` (`stops all tracks on unmount`, `extension follows mime`, `ignores recordings under 0.6s`, `auto-stops at max seconds`), `src/hooks/useAudioPlayer.test.jsx` (`falls back to speechSynthesis on TTS_UNAVAILABLE`, `never speaks empty text`, `stop cancels speech and source`).

### P07-T11 LIVE checks

1. Fetch approved models. 2. `"$PY" -m scripts.voice_bench`. 3. Dev server with `AE_TTS_ENGINE=kokoro AE_STT_ENGINE=faster_whisper`: ask a chat question, then `curl -s -o a.wav -H "X-Session-Id: <id>" http://127.0.0.1:8000/v1/tts/<assistant message id>` and inspect the header with `"$PY" -I -c "import wave;w=wave.open('a.wav');print(w.getframerate(),w.getnchannels(),w.getsampwidth())"`. 4. `curl -s -X POST http://127.0.0.1:8000/v1/stt -H "X-Session-Id: <id>" -F "audio=@a.wav"`. 5. Browser (if available): record "how many coding videos did I watch", hear the answer, interrupt it by recording again. Delete `a.wav` afterwards.

### P07-T12 Report

## Delete list

- `frontend/src/hooks/useSpeech.js`

## Do not touch

`backend/app/services/chat/*` (except reading `tts_available`), avatar files (phase 08), `docs/`.

---

## Expected Outcome

| ID | Label | Check | Expected |
|---|---|---|---|
| P07-E01 | STATIC | `grep -c "class FasterWhisperSTT\|class FakeSTT\|class DisabledSTT" backend/app/providers/stt.py` | `3` |
| P07-E02 | STATIC | `grep -c "class KokoroTTS\|class PiperTTS\|class NullTTS\|class FakeTTS" backend/app/providers/tts.py` | `4` |
| P07-E03 | STATIC | `grep -n "local_files_only" backend/app/providers/stt.py` and `grep -n "device=\"cpu\"" backend/app/providers/stt.py` | One or more lines each. |
| P07-E04 | STATIC | `grep -rnE "^\s*(import|from) (whisper|torch|soundfile)\b" backend/app` | No output (faster-whisper is imported as `faster_whisper`). |
| P07-E05 | STATIC | `grep -n "kokoro-v1.0.int8.onnx\|voices-v1.0.bin" backend/scripts/fetch_models.py` | Two or more lines. |
| P07-E06 | STATIC | `grep -n "role" backend/app/api/tts.py` | Shows the `assistant` role check. |
| P07-E07 | STATIC | `test ! -e frontend/src/hooks/useSpeech.js && grep -rn "useSpeech" frontend/src` | File absent; grep prints nothing. |
| P07-E08 | STATIC | `grep -n "isTypeSupported" frontend/src/hooks/useMicRecorder.js` and `grep -n "getTracks" frontend/src/hooks/useMicRecorder.js` | One or more lines each. |
| P07-E09 | STATIC | `grep -n "speechSynthesis" frontend/src/hooks/useAudioPlayer.js` and `grep -n "createAnalyser\|AnalyserNode" frontend/src/hooks/useAudioPlayer.js` | One or more lines each. |
| P07-E10 | STATIC | `grep -rn "aria-label" frontend/src/components/chat/MicButton.jsx` | One or more lines. |
| P07-E11 | TEST | `cd backend && "$PY" -m pytest -q tests/unit` | Exit 0. |
| P07-E12 | TEST | `cd backend && "$PY" -m pytest -q tests/integration/test_voice_routes.py` | Exit 0; `11 passed`. |
| P07-E13 | TEST | `cd backend && "$PY" -m pytest -q` | Exit 0. |
| P07-E14 | TEST | `cd frontend && npm run lint && npm run test && npm run build` | Exit 0. |
| P07-E15 | LIVE [GATED: G-DL-STT] | `cd backend && "$PY" -m scripts.fetch_models --stt` | Prints `whisper ok model=base`. |
| P07-E16 | LIVE [GATED: G-DL-TTS] | `cd backend && "$PY" -m scripts.fetch_models --tts` | Prints `kokoro ok sha256=`; `backend/scripts/model_hashes.json` has two Kokoro entries. |
| P07-E17 | LIVE [GATED: G-DL-TTS] | `cd backend && "$PY" -m scripts.voice_bench` | Prints `tts_ms_warm=<n>`; target `n < 5000` for the 2-sentence text on this CPU (record the value). |
| P07-E18 | LIVE [GATED: G-DL-STT] | Same run | `roundtrip_ok=True` and `stt_ms=<n>` recorded. |
| P07-E19 | LIVE [GATED: G-DL-TTS] | P07-T11 step 3 wave header check | Prints `24000 1 2`. |
| P07-E20 | LIVE [GATED: G-DL-STT] | P07-T11 step 4 | JSON with `"text"` containing `coding`. |
| P07-E21 | LIVE | `curl -s http://127.0.0.1:8000/readyz` with the voice engines configured | Contains `"stt":` and `"tts":` fields (values pasted). |
| P07-E22 | LIVE | Browser check (if available) | Written observations: mic permission prompt, countdown, transcript bubble, audio reply, interruption works, "basic voice" badge when TTS engine is `null`. |

---

## Phase Report Template

Copy to `docs/coding-plan/reports/phase-07-report.md`:

```markdown
# Phase 07 report
PY=<interpreter path used>
Approvals received: <G-DL-STT / G-DL-TTS / G-DL-PIPER yes/no>

| ID | Status (done/partial/not done/deviated/deferred (gate not approved)) | Evidence (command + actual output, or file:line) | Deviation notes |
|---|---|---|---|
| P07-E01 | | | |
| P07-E02 | | | |
| P07-E03 | | | |
| P07-E04 | | | |
| P07-E05 | | | |
| P07-E06 | | | |
| P07-E07 | | | |
| P07-E08 | | | |
| P07-E09 | | | |
| P07-E10 | | | |
| P07-E11 | | | |
| P07-E12 | | | |
| P07-E13 | | | |
| P07-E14 | | | |
| P07-E15 | | | |
| P07-E16 | | | |
| P07-E17 | | | |
| P07-E18 | | | |
| P07-E19 | | | |
| P07-E20 | | | |
| P07-E21 | | | |
| P07-E22 | | | |

## Measured latencies (tts_ms_first, tts_ms_warm, stt_ms)
## Files changed (created / modified / deleted)
## Decisions made during the phase
## Blockers / questions for the owner
```
