"""The single LLM door: one async generate() method, a real Ollama client and a test double."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.errors import LLMBadOutput, LLMUnavailable

logger = logging.getLogger("app.llm")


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
                 client: httpx.AsyncClient | None = None):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.keep_alive = keep_alive
        self.timeout_s = timeout_s
        self.cold_timeout_s = cold_timeout_s
        self._client = client or httpx.AsyncClient()
        self._owns_client = client is None
        self._warm = False

    def current_timeout(self) -> float:
        return self.timeout_s if self._warm else self.cold_timeout_s

    async def generate(self, *, system: str, user: str, json_schema: dict | None = None,
                       json_mode: bool = False, max_tokens: int = 300, temperature: float = 0.7,
                       timeout_s: float | None = None) -> LLMResult:
        body: dict = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        if json_schema is not None:
            body["format"] = json_schema
        elif json_mode:
            body["format"] = "json"
        timeout = timeout_s if timeout_s is not None else self.current_timeout()
        started = time.perf_counter()
        try:
            resp = await self._client.post(f"{self.base_url}/api/chat", json=body, timeout=timeout)
        except httpx.ConnectError as err:
            raise LLMUnavailable(detail=f"ollama connect error: {type(err).__name__}") from err
        except httpx.TimeoutException as err:
            raise LLMUnavailable(detail=f"ollama timeout: {type(err).__name__}") from err
        except httpx.HTTPError as err:
            raise LLMUnavailable(detail=f"ollama http error: {type(err).__name__}") from err
        if resp.status_code == 404:
            raise LLMUnavailable(detail=f"ollama 404 (model {self.model!r} not pulled?)")
        if resp.status_code >= 500:
            raise LLMUnavailable(detail=f"ollama status {resp.status_code}")
        if resp.status_code != 200:
            raise LLMUnavailable(detail=f"ollama unexpected status {resp.status_code}")
        try:
            data = resp.json()
            text = data["message"]["content"]
        except (ValueError, KeyError, TypeError) as exc:
            raise LLMBadOutput(detail="ollama response missing message content") from exc
        if not text or not str(text).strip():
            raise LLMBadOutput(detail="ollama returned empty content")
        latency_ms = int((time.perf_counter() - started) * 1000)
        self._warm = True
        result = LLMResult(text=text, model=self.model, prompt_tokens=data.get("prompt_eval_count"),
                           completion_tokens=data.get("eval_count"), latency_ms=latency_ms)
        logger.info("llm_call model=%s latency_ms=%d prompt_tokens=%s completion_tokens=%s "
                    "system_len=%d user_len=%d", self.model, latency_ms, result.prompt_tokens,
                    result.completion_tokens, len(system), len(user))
        return result

    async def warm_up(self) -> bool:
        try:
            resp = await self._client.post(
                f"{self.base_url}/api/generate",
                json={"model": self.model, "prompt": "", "keep_alive": self.keep_alive, "stream": False},
                timeout=self.cold_timeout_s,
            )
        except Exception as exc:  # warm-up must never raise
            logger.warning("llm warm_up failed: %s", type(exc).__name__)
            return False
        if resp.status_code == 200:
            self._warm = True
            return True
        logger.warning("llm warm_up status %s", resp.status_code)
        return False

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()


class FakeLLM:
    def __init__(self, *, responses: list[str] | None = None,
                 handler: Callable[[str, str], str] | None = None,
                 fail: bool = False, model: str = "fake-llm"):
        self.responses = list(responses) if responses else []
        self.handler = handler
        self.fail = fail
        self.model = model
        self.calls: list[dict] = []

    async def generate(self, *, system: str, user: str, json_schema: dict | None = None,
                       json_mode: bool = False, max_tokens: int = 300, temperature: float = 0.7,
                       timeout_s: float | None = None) -> LLMResult:
        if self.fail:
            raise LLMUnavailable(detail="FakeLLM configured to fail")
        self.calls.append({"system": system, "user": user, "json_schema": json_schema,
                           "json_mode": json_mode, "max_tokens": max_tokens})
        if self.responses:
            text = self.responses.pop(0)
        elif self.handler is not None:
            text = self.handler(system, user)
        elif json_mode or json_schema:
            text = '{"ok": true}'
        else:
            text = "ok"
        return LLMResult(text=text, model=self.model, prompt_tokens=None, completion_tokens=None,
                         latency_ms=0)

    async def warm_up(self) -> bool:
        return True
