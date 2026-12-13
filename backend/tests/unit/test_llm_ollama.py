import json
import logging

import httpx
import pytest

from app.core.errors import LLMBadOutput, LLMUnavailable
from app.providers.llm import OllamaLLM


def _ok(content="hello"):
    return {"message": {"role": "assistant", "content": content}, "prompt_eval_count": 5, "eval_count": 3}


def _make(handler, **kw):
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return OllamaLLM(client=client, **kw)


def _capture(store, content="hello"):
    def handler(request: httpx.Request) -> httpx.Response:
        store.append(json.loads(request.content))
        return httpx.Response(200, json=_ok(content))
    return handler


async def test_generate_sends_model_keep_alive_and_options():
    seen = []
    llm = _make(_capture(seen))
    res = await llm.generate(system="s", user="u", max_tokens=42)
    body = seen[0]
    assert body["model"] == "llama3.2:3b"
    assert body["keep_alive"] == "30m"
    assert body["stream"] is False
    assert body["options"]["num_predict"] == 42
    assert res.text == "hello" and res.prompt_tokens == 5 and res.completion_tokens == 3


async def test_json_schema_sets_format():
    seen = []
    schema = {"type": "object", "properties": {"a": {"type": "integer"}}}
    llm = _make(_capture(seen))
    await llm.generate(system="s", user="u", json_schema=schema)
    assert seen[0]["format"] == schema


async def test_json_mode_sets_format_json():
    seen = []
    llm = _make(_capture(seen))
    await llm.generate(system="s", user="u", json_mode=True)
    assert seen[0]["format"] == "json"


async def test_connect_error_raises_llm_unavailable():
    def handler(request):
        raise httpx.ConnectError("boom")
    llm = _make(handler)
    with pytest.raises(LLMUnavailable):
        await llm.generate(system="s", user="u")


async def test_404_raises_llm_unavailable():
    llm = _make(lambda request: httpx.Response(404, json={"error": "model not found"}))
    with pytest.raises(LLMUnavailable):
        await llm.generate(system="s", user="u")


async def test_empty_content_raises_bad_output():
    llm = _make(_capture([], content=""))
    with pytest.raises(LLMBadOutput):
        await llm.generate(system="s", user="u")


async def test_current_timeout_cold_then_warm():
    llm = _make(_capture([]))
    assert llm.current_timeout() == 180.0
    await llm.generate(system="s", user="u")
    assert llm.current_timeout() == 60.0


async def test_warm_up_never_raises():
    def handler(request):
        raise httpx.ConnectError("down")
    llm = _make(handler)
    assert await llm.warm_up() is False


async def test_prompt_text_not_logged(caplog):
    llm = _make(_capture([], content="REPLY_TEXT_456"))
    with caplog.at_level(logging.DEBUG):
        await llm.generate(system="s", user="SECRET_TITLE_123")
    assert "SECRET_TITLE_123" not in caplog.text
    assert "REPLY_TEXT_456" not in caplog.text


async def test_model_name_is_config_only():
    seen = []
    llm = _make(_capture(seen), model="other:7b")
    await llm.generate(system="s", user="u")
    assert seen[0]["model"] == "other:7b"
