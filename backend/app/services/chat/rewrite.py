"""Follow-up detection and standalone-question rewrite (one cheap LLM call, follow-ups only)."""
from __future__ import annotations

import logging
import re

from app.core.errors import AppError
from app.prompts.rewrite import REWRITE_SYSTEM, Rewritten, build_rewrite_user
from app.providers.llm import LLM
from app.providers.llm_json import generate_json

logger = logging.getLogger("app.chat.rewrite")

_STARTS = re.compile(r"(?i)^\s*(and|what about|how about|why|but|so|also|the other|that one|those|this|"
                     r"which one)\b")
_PRONOUNS = {"it", "that", "those", "they", "them", "this", "one"}
_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?", re.UNICODE)


def is_follow_up(message: str, history: list[dict]) -> bool:
    if not any(m.get("role") == "user" for m in history):
        return False
    words = message.split()
    if len(words) <= 6 or _STARTS.search(message):
        return True
    letters = [w.lower() for w in _WORD.findall(message)]
    if any(w in _PRONOUNS for w in letters):
        return not any(len(w) >= 4 and w not in _PRONOUNS for w in letters)
    return False


async def rewrite(llm: LLM, message: str, history: list[dict], *, max_tokens: int = 60) -> str | None:
    recent = history[-4:]
    try:
        obj, _, _ = await generate_json(llm, system=REWRITE_SYSTEM, user=build_rewrite_user(message, recent),
                                        schema=Rewritten, retries=0, max_tokens=max_tokens, temperature=0.0)
    except AppError as exc:
        logger.info("rewrite_failed code=%s", exc.code)
        return None
    except Exception:  # a rewrite failure must never break the turn
        logger.info("rewrite_failed code=unexpected")
        return None
    question = obj.standalone_question.strip()  # type: ignore[attr-defined]
    return question or None
