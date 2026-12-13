# Phase 01: LLM door and legacy safety hotfixes

## Goal

1. Build the single LLM interface the whole new app will use: `LLM` protocol with one async `generate()` door, `OllamaLLM` (real, local) and `FakeLLM` (tests), plus a strict JSON helper with retries.
2. Remove Groq everywhere and make the legacy app honest and safe until it is deleted in phase 06: no `/proxy_audio` route, no devil mode (backend and frontend), no fake success, no canned replies, no `confidence = 1.0`, no exception text sent to clients, upload validated before the wipe.

## Prerequisites

- Phase 00 checker verdict has zero FAIL.
- `$PY` works; Ollama running (only for the LIVE smoke test).

## Safety rules for this phase

S1-S6, S9-S11. Do **not** start the legacy app (it connects to the owner's database on 5432). Legacy changes are verified statically and by `py_compile`. Never call legacy `POST /upload` or `POST /analyze`.

## Dependencies

- Add to `$PY`: none beyond phase 00 (`httpx`, `pydantic` already installed).
- Remove from `backend/requirements.txt`: the line `groq` (owner decision: no Groq anywhere). Do **not** run `pip uninstall` in any venv (that is G-DEP-RM, phase 06).

## Model needed

Unit tests: `FakeLLM` and `httpx.MockTransport` only. One LIVE smoke script needs the real Ollama model `llama3.2:3b`.

---

## Task cards

### P01-T01 Package skeleton and errors (minimal)

Create empty `__init__.py` files: `backend/app/__init__.py`, `backend/app/core/__init__.py`, `backend/app/providers/__init__.py`, `backend/scripts/__init__.py`.

Create `backend/app/core/errors.py` (phase 02 extends it; keep these names stable):

```python
class AppError(Exception):
    code: str = "INTERNAL"
    http_status: int = 500
    retryable: bool = True
    user_message: str = "Something went wrong on our side."

    def __init__(self, user_message: str | None = None, *, detail: str | None = None):
        super().__init__(detail or user_message or self.user_message)
        if user_message:
            self.user_message = user_message
        self.detail = detail          # for server logs only, never returned to clients


class LLMUnavailable(AppError):
    code, http_status, retryable = "LLM_UNAVAILABLE", 503, True
    user_message = "Your twin's brain is still waking up. Try again in a moment."


class LLMBadOutput(AppError):
    code, http_status, retryable = "LLM_BAD_OUTPUT", 503, True
    user_message = "Your twin got tongue-tied. Try asking again."
```

### P01-T02 The `LLM` door: `backend/app/providers/llm.py`

Exact public surface:

```python
@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    prompt_tokens: int | None
    completion_tokens: int | None
    latency_ms: int


class LLM(Protocol):
    model: str

    async def generate(self, *, system: str, user: str, json_schema: dict | None = None,
                       json_mode: bool = False, max_tokens: int = 300, temperature: float = 0.7,
                       timeout_s: float | None = None) -> LLMResult: ...


class OllamaLLM:
    def __init__(self, *, base_url: str = "http://127.0.0.1:11434", model: str = "llama3.2:3b",
                 keep_alive: str = "30m", timeout_s: float = 60.0, cold_timeout_s: float = 180.0,
                 client: httpx.AsyncClient | None = None): ...
    async def generate(...same signature as the protocol...) -> LLMResult: ...
    async def warm_up(self) -> bool: ...          # not part of the protocol
    def current_timeout(self) -> float: ...       # cold_timeout_s until the first success, then timeout_s
    async def aclose(self) -> None: ...


class FakeLLM:
    def __init__(self, *, responses: list[str] | None = None,
                 handler: Callable[[str, str], str] | None = None,
                 fail: bool = False, model: str = "fake-llm"): ...
    calls: list[dict]      # one dict per generate(): {"system", "user", "json_schema", "json_mode", "max_tokens"}
    async def generate(...) -> LLMResult: ...
    async def warm_up(self) -> bool: return True
```

`OllamaLLM.generate` rules:

1. `POST {base_url}/api/chat` with JSON body:
   `{"model": self.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "stream": false, "keep_alive": self.keep_alive, "options": {"temperature": temperature, "num_predict": max_tokens}}`.
   If `json_schema` is given set `"format": json_schema` (Ollama structured output); elif `json_mode` set `"format": "json"`.
2. Timeout: `timeout_s` argument if given, else `current_timeout()`.
3. Map failures to `LLMUnavailable(detail=...)`: `httpx.ConnectError`, `httpx.TimeoutException`, HTTP 404 (model not pulled), HTTP 5xx. Empty `message.content` raises `LLMBadOutput`.
4. Return `LLMResult(text=data["message"]["content"], model=self.model, prompt_tokens=data.get("prompt_eval_count"), completion_tokens=data.get("eval_count"), latency_ms=<measured>)`. After the first success set the warm flag.
5. Logging: log model, latency, token counts, prompt **lengths** only. Never log `system`, `user` or the reply text.

`OllamaLLM.warm_up`: `POST {base_url}/api/generate` with `{"model": self.model, "prompt": "", "keep_alive": self.keep_alive, "stream": false}` and `cold_timeout_s`; returns `True` on HTTP 200, `False` otherwise; **never raises**; sets the warm flag on success.

`FakeLLM.generate`: if `fail` raise `LLMUnavailable`; append to `calls`; if `responses` is non-empty pop the first; elif `handler` return `handler(system, user)`; else return `'{"ok": true}'` when `json_mode or json_schema`, otherwise `"ok"`. `latency_ms=0`, token counts `None`.

### P01-T03 Strict JSON helper: `backend/app/providers/llm_json.py`

```python
async def generate_json(llm: LLM, *, system: str, user: str, schema: type[BaseModel],
                        retries: int = 2, max_tokens: int = 300, temperature: float = 0.2,
                        check: Callable[[BaseModel], list[str]] | None = None
                        ) -> tuple[BaseModel, LLMResult, int]:
    """Returns (validated object, last LLMResult, attempts used). Raises LLMBadOutput after retries+1 bad
    attempts. LLMUnavailable propagates immediately (never retried)."""
```

Per attempt: call `llm.generate(system=..., user=..., json_schema=schema.model_json_schema(), json_mode=True, max_tokens=..., temperature=...)`; strip a surrounding Markdown code fence if present; `json.loads`; `schema.model_validate`; then `check(obj)` (a list of problem strings, empty = fine). On any problem, the next attempt's `user` is the original `user` plus `"\n\nYour previous output was invalid: <problems joined by '; '>. Return only JSON that matches the schema."` Problems are truncated to 300 characters and never include the model's raw output.

### P01-T04 Unit tests (FakeLLM / MockTransport, no model)

Create `backend/tests/unit/test_llm_ollama.py` (use `httpx.MockTransport` passed via `client=httpx.AsyncClient(transport=...)`):

- `test_generate_sends_model_keep_alive_and_options` (body has `model == "llama3.2:3b"` from the constructor, `keep_alive == "30m"`, `stream is False`, `options.num_predict == max_tokens`)
- `test_json_schema_sets_format` (body `format` equals the schema dict)
- `test_json_mode_sets_format_json`
- `test_connect_error_raises_llm_unavailable`
- `test_404_raises_llm_unavailable`
- `test_empty_content_raises_bad_output`
- `test_current_timeout_cold_then_warm` (180.0 before first success, 60.0 after)
- `test_warm_up_never_raises` (transport raises ConnectError; `warm_up()` returns `False`)
- `test_prompt_text_not_logged` (generate with `user="SECRET_TITLE_123"`; `"SECRET_TITLE_123" not in caplog.text`)
- `test_model_name_is_config_only` (constructing with `model="other:7b"` sends `"other:7b"`)

Create `backend/tests/unit/test_llm_json.py`:

- `test_valid_json_first_try` (attempts == 1)
- `test_code_fence_is_stripped`
- `test_invalid_then_valid_retries` (responses `["not json", '{"answer": "hi"}']`, attempts == 2, second call's `user` contains `"Your previous output was invalid"`)
- `test_check_problems_trigger_retry`
- `test_exhausted_raises_bad_output` (3 bad responses with `retries=2`)
- `test_unavailable_is_not_retried` (`FakeLLM(fail=True)`, raises `LLMUnavailable`, no retry)

Create `backend/tests/unit/test_fake_llm.py`: `test_fake_records_calls`, `test_fake_responses_in_order`, `test_fake_fail_raises`.

### P01-T05 LIVE smoke script: `backend/scripts/llm_smoke.py`

Runnable as `cd backend && "$PY" -m scripts.llm_smoke [--model NAME]`. Steps: build `OllamaLLM(model=args.model or "llama3.2:3b")`; time `warm_up()`; time one plain `generate(system="You are terse.", user="Say hello in 3 words.", max_tokens=20)`; call `generate_json` with a schema `{"items": [{"i": int, "category": str}]}` on three hard-coded harmless titles; print exactly these lines: `warm_up_ok=<bool> warm_up_ms=<int>`, `plain_ms=<int>`, `json_attempts=<int> json_ms=<int>`, then `SMOKE OK` (or `SMOKE FAILED: <error code>` and exit 1). It must not print prompt or reply text.

### P01-T06 Legacy: replace Groq with the door

- `backend/config/settings.py`: delete `GROQ_API_KEY` and `GROQ_MODEL`; add `OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")` and `LLM_MODEL: str = os.getenv("LLM_MODEL", "llama3.2:3b")`.
- `backend/.env.example`: append `OLLAMA_BASE_URL=http://127.0.0.1:11434` and `LLM_MODEL=llama3.2:3b` (names and safe defaults only).
- `backend/ai_engine/summarizer.py`: rewrite. No `groq` import, no module-level client. Keep `generate_summary(prompt, system_prompt=...) -> str` and `generate_avatar_persona(user_summary) -> str`. `generate_summary` builds an `OllamaLLM` from settings and runs `llm.generate(...)` through a helper `_run_sync(coro, timeout)` that executes `asyncio.run(coro)` in a `concurrent.futures.ThreadPoolExecutor(max_workers=1)` and waits with a timeout (works from sync and async callers). On any failure it **raises** `LegacyLLMError(RuntimeError)`; it never returns an error string. Delete `generate_error_fallback_summary`.
- `backend/requirements.txt`: delete the line `groq`.

### P01-T07 Legacy: fail loudly

- `backend/services/chat_service.py`: delete the devil branch (lines 18-31 today) and the canned fallback list (lines 57-66 today). If `summarizer.generate_summary` raises, let it propagate. Remove `confidence=1.0` from the returned `ChatResponse`.
- `backend/schemas/chat_schema.py`: delete `mode` and `confidence`; `question: str = Field(min_length=1, max_length=500)`.
- `backend/routes/interact.py`: remove `mode` (the `Form("mirror")` parameter and both `mode=` arguments); catch `LegacyLLMError` and return HTTP 503 with body `{"error": {"code": "LLM_UNAVAILABLE", "message": "Your twin's brain is still waking up. Try again in a moment.", "retryable": true}}`; replace `print(...)` with `logger.warning(...)`; replace `detail=f"Voice processing error: {str(e)}"` with a generic message `"Voice processing failed."`.
- `backend/services/autopsy_service.py`: stop importing `client, settings` from the summarizer; call `summarizer.generate_summary(...)` and `json.loads` the result; delete the "The Unknown" and "The Glitch" fake reports; on any failure raise. `backend/routes/autopsy.py`: replace `detail=str(e)` with `detail="Report generation failed."` and status 503.
- `backend/services/analysis_service.py`: if `pinecone_client.upsert_vectors` returns `False`, raise `RuntimeError("EMBEDDINGS_NOT_STORED")`; if `clusters` is empty, raise `RuntimeError("CLUSTERING_FAILED")`; in the `except` block call `db.rollback()` **before** `crud.update_analysis_job(..., status='failed', error_message=<ExceptionClassName and code only, never str(e) of an HTTP/LLM error>)`. The job must never become `completed` after an exception.
- `backend/middleware/error_handler.py`: the global handler returns `{"error": {"code": "INTERNAL", "message": "Something went wrong on our side.", "retryable": true}}`; remove `"message": str(exc)`.

### P01-T08 Legacy: remove the SSRF route and validate before wipe

- Delete `backend/routes/proxy.py`; in `backend/main.py` delete the two lines `from routes import proxy` and `app.include_router(proxy.router, tags=["Proxy"])`.
- `backend/routes/upload.py`: reject when `file.filename` is `None` or `not file.filename.lower().endswith(".zip")` (400).
- `backend/services/upload_service.py`: reorder so the steps are: save temp file, extract, detect type, parse; **if `len(parsed_posts) == 0` raise `HTTPException(status_code=422, detail="No watch history entries found. Choose JSON format in Google Takeout.")`**; only then `crud.clear_all_data(db)` and `pinecone_client.clear_index()`; then metadata and inserts. The line containing `clear_all_data(` must come after the line containing `parser.parse(`.

### P01-T09 Frontend: remove devil mode and the proxy path

- `frontend/src/pages/ChatPage.jsx`: remove `DEVIL_AVATAR_URL`, the `mode` state, `shake` state, `toggleMode`, the devil pitch/rate block in `speakText`, the mode argument to `sendQuestion`, `formData.append('mode', ...)`, the mode toggle UI, the "Autonomous Agent" indicator, the devil terminal-style bubble branches, the `@keyframes shake` inline style, and the `modelUrl` switch (always pass `MIRROR_AVATAR_URL`; the avatar itself is replaced in phase 08). One balanced look: keep the existing mirror styling.
- `frontend/src/services/chatService.js`: `sendQuestion(question, jobId)` without `mode`.
- `frontend/src/utils/LipSyncController.js`: delete the `/proxy_audio` branch; if the audio URL is not on `API_BASE_URL`, play it with `new Audio(url)` without lip-sync.
- Verify `npm run build` from `frontend/` exits 0. Do not add or remove npm packages.

### P01-T10 Report

Fill the template at the bottom.

## Delete list

- `backend/routes/proxy.py` (owner decision: remove SSRF route).

## Do not touch

`backend/database/*`, `backend/parsers/*`, `backend/websocket/*`, `backend/ai_engine/{embeddings,sentiment,clustering,pinecone_client,embeddings_retriever}.py`, `extension/`, `frontend/package.json`, `docs/` (except your report).

---

## Expected Outcome

| ID | Label | Check | Expected |
|---|---|---|---|
| P01-E01 | STATIC | `grep -c "class LLMResult\|class LLM(Protocol)\|class OllamaLLM\|class FakeLLM" backend/app/providers/llm.py` | `4` |
| P01-E02 | STATIC | `grep -c "async def generate" backend/app/providers/llm.py` | `3` (protocol, OllamaLLM, FakeLLM); no other public generation method (`grep -cE "def (complete|chat|ask|generate_text)\b" backend/app/providers/llm.py` is `0`). |
| P01-E03 | STATIC | `grep -n "keep_alive" backend/app/providers/llm.py` | At least 2 lines (constructor and request body). |
| P01-E04 | STATIC | `grep -c "async def generate_json" backend/app/providers/llm_json.py` | `1` |
| P01-E05 | STATIC | `grep -c "class LLMUnavailable\|class LLMBadOutput\|class AppError" backend/app/core/errors.py` | `3` |
| P01-E06 | TEST | `cd backend && "$PY" -m pytest -q tests/unit/test_llm_ollama.py tests/unit/test_llm_json.py tests/unit/test_fake_llm.py` | Exit 0; output contains `19 passed`. |
| P01-E07 | TEST | `cd backend && "$PY" -m ruff check app tests scripts` | Exit 0. |
| P01-E08 | LIVE | `cd backend && "$PY" -m scripts.llm_smoke` | Last line `SMOKE OK`; lines `warm_up_ok=True`, `plain_ms=`, `json_attempts=` present. Paste the timing lines. |
| P01-E09 | STATIC | Global G-01 (`groq`) | No output. |
| P01-E10 | STATIC | Global G-02 (`devil`) | No output. |
| P01-E11 | STATIC | Global G-03 (`proxy_audio`) and `test ! -e backend/routes/proxy.py` | No output; the file is absent. |
| P01-E12 | STATIC | Global G-04 (fake confidence) and `grep -n "confidence" backend/schemas/chat_schema.py backend/services/chat_service.py` | No output for both. |
| P01-E13 | STATIC | Global G-05 (`Analysis unavailable`) and `grep -n "The Glitch\|The Unknown\|API Quota Exceeded\|Groq Error" backend -r --include=*.py --exclude-dir=venv` | No output for both. |
| P01-E14 | STATIC | Global G-09 (exception text to clients) | No output. |
| P01-E15 | STATIC | `grep -n "clear_all_data(\|parser.parse(" backend/services/upload_service.py` | Two lines; the `parser.parse(` line number is smaller than the `clear_all_data(` line number. |
| P01-E16 | STATIC | `grep -n "status_code=422" backend/services/upload_service.py` | One line. |
| P01-E17 | STATIC | `grep -n "lower().endswith(\".zip\")" backend/routes/upload.py` | One line. |
| P01-E18 | STATIC | `grep -n "db.rollback()" backend/services/analysis_service.py` | At least one line inside the `except` block (before the failed-status update). |
| P01-E19 | STATIC | `grep -n "EMBEDDINGS_NOT_STORED\|CLUSTERING_FAILED" backend/services/analysis_service.py` | Two lines. |
| P01-E20 | STATIC | `grep -n "^\s*mode\b\|Form(\"mirror\")\|mode=" backend/routes/interact.py backend/schemas/chat_schema.py backend/services/chat_service.py` | No output. |
| P01-E21 | STATIC | `grep -n "str(exc)" backend/middleware/error_handler.py` | No output. |
| P01-E22 | TEST | `"$PY" -m py_compile backend/main.py backend/config/settings.py backend/ai_engine/summarizer.py backend/services/chat_service.py backend/services/autopsy_service.py backend/services/analysis_service.py backend/services/upload_service.py backend/routes/interact.py backend/routes/autopsy.py backend/routes/upload.py backend/schemas/chat_schema.py backend/middleware/error_handler.py` | Exit 0. |
| P01-E23 | STATIC | `grep -n "^groq" backend/requirements.txt` | No output. |
| P01-E24 | STATIC | `grep -n "OLLAMA_BASE_URL\|LLM_MODEL" backend/config/settings.py backend/.env.example` | At least 4 lines. |
| P01-E25 | TEST | `cd frontend && npm run build` | Exit 0. |
| P01-E26 | STATIC | `grep -n "mode" frontend/src/services/chatService.js` | No output. |
| P01-E27 | STATIC | `grep -n "print(" backend/scripts/llm_smoke.py | grep -v "warm_up_ok=\|plain_ms=\|json_attempts=\|SMOKE"` | No output (every `print` emits only one of the documented lines; no prompt or reply text). |

---

## Phase Report Template

Copy to `docs/coding-plan/reports/phase-01-report.md`:

```markdown
# Phase 01 report
PY=<interpreter path used>
Approvals received: <list or none>

| ID | Status (done/partial/not done/deviated/deferred (gate not approved)) | Evidence (command + actual output, or file:line) | Deviation notes |
|---|---|---|---|
| P01-E01 | | | |
| P01-E02 | | | |
| P01-E03 | | | |
| P01-E04 | | | |
| P01-E05 | | | |
| P01-E06 | | | |
| P01-E07 | | | |
| P01-E08 | | | |
| P01-E09 | | | |
| P01-E10 | | | |
| P01-E11 | | | |
| P01-E12 | | | |
| P01-E13 | | | |
| P01-E14 | | | |
| P01-E15 | | | |
| P01-E16 | | | |
| P01-E17 | | | |
| P01-E18 | | | |
| P01-E19 | | | |
| P01-E20 | | | |
| P01-E21 | | | |
| P01-E22 | | | |
| P01-E23 | | | |
| P01-E24 | | | |
| P01-E25 | | | |
| P01-E26 | | | |
| P01-E27 | | | |

## Files changed (created / modified / deleted)
## Decisions made during the phase
## Blockers / questions for the owner
```
