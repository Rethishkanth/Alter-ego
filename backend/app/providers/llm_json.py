"""Strict JSON generation on top of the LLM door, with validation and retries."""
from __future__ import annotations

import json
import re
from collections.abc import Callable

from pydantic import BaseModel, ValidationError

from app.core.errors import LLMBadOutput
from app.providers.llm import LLM, LLMResult

_FENCE = re.compile(r"^\s*```[a-zA-Z0-9]*\s*\n?(.*?)\n?\s*```\s*$", re.DOTALL)


def _strip_fence(text: str) -> str:
    m = _FENCE.match(text)
    return m.group(1) if m else text


async def generate_json(llm: LLM, *, system: str, user: str, schema: type[BaseModel],
                        retries: int = 2, max_tokens: int = 300, temperature: float = 0.2,
                        check: Callable[[BaseModel], list[str]] | None = None
                        ) -> tuple[BaseModel, LLMResult, int]:
    """Returns (validated object, last LLMResult, attempts used). Raises LLMBadOutput after retries+1 bad
    attempts. LLMUnavailable propagates immediately (never retried)."""
    json_schema = schema.model_json_schema()
    current_user = user
    last_problems: list[str] = []
    for attempt in range(1, retries + 2):
        result = await llm.generate(system=system, user=current_user, json_schema=json_schema,
                                    json_mode=True, max_tokens=max_tokens, temperature=temperature)
        problems: list[str] = []
        obj: BaseModel | None = None
        try:
            data = json.loads(_strip_fence(result.text))
            obj = schema.model_validate(data)
        except json.JSONDecodeError:
            problems = ["output was not valid JSON"]
        except ValidationError as exc:
            problems = [f"{'.'.join(str(p) for p in err['loc']) or 'root'}: {err['msg']}"
                        for err in exc.errors()]
        if obj is not None and check is not None:
            problems = list(check(obj))
        if obj is not None and not problems:
            return obj, result, attempt
        last_problems = problems
        joined = "; ".join(problems)[:300]
        current_user = (f"{user}\n\nYour previous output was invalid: {joined}. "
                        "Return only JSON that matches the schema.")
    raise LLMBadOutput(detail=f"invalid JSON after {retries + 1} attempts: "
                              f"{'; '.join(last_problems)[:300]}")
