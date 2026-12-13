import pytest

from app.core.errors import LLMUnavailable
from app.providers.llm import FakeLLM


async def test_fake_records_calls():
    llm = FakeLLM()
    res = await llm.generate(system="s", user="u", json_mode=True, max_tokens=10)
    assert res.text == '{"ok": true}'
    assert llm.calls == [{"system": "s", "user": "u", "json_schema": None, "json_mode": True,
                          "max_tokens": 10}]
    assert (await llm.generate(system="s", user="u")).text == "ok"


async def test_fake_responses_in_order():
    llm = FakeLLM(responses=["a", "b"], handler=lambda s, u: "h")
    assert (await llm.generate(system="s", user="u")).text == "a"
    assert (await llm.generate(system="s", user="u")).text == "b"
    assert (await llm.generate(system="s", user="u")).text == "h"


async def test_fake_fail_raises():
    llm = FakeLLM(fail=True)
    with pytest.raises(LLMUnavailable):
        await llm.generate(system="s", user="u")
