"""Output guard: problems found in a generated answer. An empty list means the answer is acceptable."""
from __future__ import annotations

import re
from typing import Any

MAX_ANSWER_WORDS = 60
NUMBER_INTENTS = frozenset({"stats_count", "stats_top", "stats_time", "compare", "summary", "opinion"})

_MARKERS = ("How to answer", "Known facts", "<evidence>", "<stats>", "SYSTEM:", "gsk_", "http://",
            "https://")
DIAGNOSIS_RE = re.compile(r"(?i)\byou (are|seem|might be|may be) (depressed|anxious|bipolar|adhd|autistic|"
                        r"lonely|addicted)\b")
_FEELINGS = re.compile(r"(?i)\byou (really )?(love|loved|adore|hate|hated|enjoy|enjoyed|feel|felt)\b")
# Only mild insults and loaded words; no slurs are spelled out in the source.
_BANNED = ("criminal", "dangerous", "idiot", "stupid", "worthless", "pathetic", "loser", "lazy")
_BANNED_RE = re.compile(r"(?i)\b(" + "|".join(_BANNED) + r")\b")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _numbers_in(value: Any, out: set[float]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        out.add(float(value))
        if isinstance(value, float):
            out.add(float(round(value)))
            out.add(float(round(100 * value)))
    elif isinstance(value, str):
        out.update(float(m) for m in _NUMBER.findall(value))
    elif isinstance(value, dict):
        for item in value.values():
            _numbers_in(item, out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _numbers_in(item, out)


def allowed_numbers(stats: dict | None) -> set[float]:
    base: set[float] = set()
    _numbers_in(stats or {}, base)
    allowed = set(base)
    for n in base:
        allowed.update({n - 1, n + 1})
    return allowed


def check_answer(answer: str, *, intent: str, stats: dict | None, evidence_ids: set[str],
                 max_words: int = MAX_ANSWER_WORDS) -> list[str]:
    problems: list[str] = []
    text = (answer or "").strip()
    if not text:
        return ["answer is empty"]
    if len(text.split()) > max_words:
        problems.append(f"answer is longer than {max_words} words")
    if any(marker in text for marker in _MARKERS):
        problems.append("answer repeats prompt text or contains a link")
    if DIAGNOSIS_RE.search(text):
        problems.append("answer diagnoses the user")
    if _FEELINGS.search(text):
        problems.append("answer invents feelings; say what the user watched instead")
    if _BANNED_RE.search(text):
        problems.append("answer uses a banned word")
    if intent in NUMBER_INTENTS:
        allowed = allowed_numbers(stats)
        bad = sorted({m for m in _NUMBER.findall(text) if float(m) not in allowed})
        if bad:
            problems.append("answer contains numbers that are not in <stats>: " + ", ".join(bad[:5]))
    return problems


def filter_citations(cited: list[str], evidence_ids: set[str]) -> tuple[list[str], int]:
    """Unknown cited ids are dropped and counted; they are never a retry reason."""
    kept = [c for c in dict.fromkeys(cited) if c in evidence_ids]
    return kept, len(set(cited)) - len(kept)
