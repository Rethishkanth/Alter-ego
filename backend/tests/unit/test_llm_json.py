import pytest
from pydantic import BaseModel

from app.core.errors import LLMBadOutput, LLMUnavailable
from app.providers.llm import FakeLLM
from app.providers.llm_json import generate_json


class Answer(BaseModel):
    answer: str


async def test_valid_json_first_try():
    llm = FakeLLM(responses=['{"answer": "hi"}'])
    obj, _res, attempts = await generate_json(llm, system="s", user="u", schema=Answer)
    assert obj.answer == "hi" and attempts == 1


async def test_code_fence_is_stripped():
    llm = FakeLLM(responses=['```json\n{"answer": "hi"}\n```'])
    obj, _res, attempts = await generate_json(llm, system="s", user="u", schema=Answer)
    assert obj.answer == "hi" and attempts == 1


async def test_invalid_then_valid_retries():
    llm = FakeLLM(responses=["not json", '{"answer": "hi"}'])
    obj, _res, attempts = await generate_json(llm, system="s", user="u", schema=Answer)
    assert obj.answer == "hi" and attempts == 2
    assert "Your previous output was invalid" in llm.calls[1]["user"]
    assert "not json" not in llm.calls[1]["user"]


async def test_check_problems_trigger_retry():
    llm = FakeLLM(responses=['{"answer": "bad"}', '{"answer": "good"}'])

    def check(obj):
        return ["answer must be good"] if obj.answer != "good" else []

    obj, _res, attempts = await generate_json(llm, system="s", user="u", schema=Answer, check=check)
    assert obj.answer == "good" and attempts == 2
    assert "answer must be good" in llm.calls[1]["user"]


async def test_exhausted_raises_bad_output():
    llm = FakeLLM(responses=["x", "y", "z"])
    with pytest.raises(LLMBadOutput):
        await generate_json(llm, system="s", user="u", schema=Answer, retries=2)
    assert len(llm.calls) == 3


async def test_unavailable_is_not_retried():
    llm = FakeLLM(fail=True)
    with pytest.raises(LLMUnavailable):
        await generate_json(llm, system="s", user="u", schema=Answer, retries=2)
    assert llm.calls == []
