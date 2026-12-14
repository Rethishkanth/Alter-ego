"""Output guard: problems found in a generated answer. An empty list means the answer is acceptable."""
from __future__ import annotations

import re
from typing import Any

MAX_ANSWER_WORDS = 60
NUMBER_INTENTS = frozenset({"stats_count", "stats_top", "stats_time", "compare", "summary", "opinion",
                            "preference", "preference_explain"})

_MARKERS = ("How to answer", "Known facts", "<evidence>", "<stats>", "SYSTEM:", "gsk_", "http://",
            "https://")
DIAGNOSIS_RE = re.compile(r"(?i)\byou (are|seem|might be|may be) (depressed|anxious|bipolar|adhd|autistic|"
                        r"lonely|addicted)\b")
_FEELINGS = re.compile(r"(?i)\byou (?:\w+ )?(?:really )?(love|loved|adore|hate|hated|enjoy|enjoyed|feel|felt)"
                       r"\b")
# Only mild insults and loaded words; no slurs are spelled out in the source.
_BANNED = ("criminal", "dangerous", "idiot", "stupid", "worthless", "pathetic", "loser", "lazy")
_BANNED_RE = re.compile(r"(?i)\b(" + "|".join(_BANNED) + r")\b")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_STIFF = re.compile(r"(?i)\b(?:based on the (?:provided|given)|provided context|"
                    r"according to the (?:data|stats))\b")
_NEGATIVE = re.compile(r"(?i)\b(?:no|nope|not|nothing|never|hardly|nowhere|none|neither|isn't|aren't|"
                       r"doesn't|don't|didn't|haven't)\b|n't\b")
_DENIAL = re.compile(r"(?i)(?:^\W*(?:no|nope|nah)\b|\b(?:nope|nah|no sign|not really|nothing|hardly|never|"
                     r"(?:doesn't|don't|does not|do not) (?:look|show|see|seem|think)|isn't|aren't|"
                     r"not (?:into|your))\b)")
_BIG = re.compile(r"(?i)\b(?:clearly|all over|definitely|big thing|a lot|main thing|obsessed)\b")
_YES_START = re.compile(r"(?i)^\W*(?:yeah|yes|yep|definitely|oh yeah|for sure|absolutely)\b")
_WORD = re.compile(r"[^\W\d_]{5,}")
_JARGON = re.compile(r"(?i)\b(?:verdict|a_little|a_lot|draft)\b|shows? up none")
_MISSING = re.compile(r"(?i)\b(?:missing|nothing about|not in your history|doesn't show up)\b")
_QUOTED_TITLE = re.compile(r"[\"“][^\"”]{3,}[\"”]")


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


_UNITS = r"(?:hours?|hrs?|minutes?|mins?|days?|weeks?|months?|years?|seconds?)"
# a duration claim: a number before a unit ("32 hours"), or hours/minutes on their own ("hours of it");
# "these days" or "every day" are plain phrases, not units
_TIME_UNIT = re.compile(rf"(?i)\b\d[\d.,]*\s*{_UNITS}\b|\b(?:hours?|hrs?|minutes?|mins?)\b")
# The counts cover the whole history, so a recency or time-of-day claim would be made up.
_TIME_QUALIFIER = re.compile(r"(?i)\b(?:lately|recently|these days|nowadays|at night|in the morning|"
                             r"this (?:week|month|year)|last (?:week|month|year)|today|tonight|right now|"
                             r"currently|at the moment)\b")
STRICT_INTENTS = frozenset({"preference", "preference_explain"})


def exact_numbers(stats: dict | None) -> set[float]:
    base: set[float] = set()
    _numbers_in(stats or {}, base)
    return base


def topic_mentioned(text: str, topic: str | None) -> bool:
    """The answer names the asked topic (a word stem of it, or its category label for words like "coding")."""
    if not topic:
        return True
    from app.services.chat.slots import category_for_topic
    from app.taxonomy import CATEGORIES, CATEGORY_SYNONYMS

    low = text.lower()
    words = [w for w in re.findall(r"[^\W\d_]{3,}", topic.lower())]
    if any(w[:5] in low for w in words):
        return True
    key = category_for_topic(topic)
    if key:
        label_words = re.findall(r"[^\W\d_]{4,}", CATEGORIES[key].lower()) + [key.split("_")[0]]
        label_words += [w for w in CATEGORY_SYNONYMS.get(key, []) if len(w) >= 4]
        return any(w[:5] in low for w in label_words)
    return False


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
    if _STIFF.search(text):
        problems.append("answer sounds stiff; talk like a friend")
    if intent in ("preference", "preference_explain"):
        if "?" in text:
            problems.append("do not ask a question; the follow-up offer is added separately")
        if _JARGON.search(text):
            problems.append("answer repeats internal words; talk like a friend")
    if intent == "preference":
        verdict = (stats or {}).get("verdict")
        if _QUOTED_TITLE.search(text):
            problems.append("answer quotes a title; do not name titles here")
        if len(text.split()) < 3:
            problems.append("answer is too short; say it in a full sentence")
        if verdict == "none" and (not _NEGATIVE.search(text) or _YES_START.search(text)):
            problems.append("the verdict is none, so say no")
        if verdict in ("yes", "a_lot") and _DENIAL.search(text):
            problems.append("the verdict is positive, so do not deny it")
        if verdict == "a_little" and (_BIG.search(text) or _YES_START.search(text)):
            problems.append("the verdict is a little, so do not oversell it")
    if intent == "preference_explain" and (stats or {}).get("verdict") not in (None, "none"):
        if _MISSING.search(text):
            problems.append("the topic is in the history, so do not say it is missing")
        titles = [t for t in (stats or {}).get("_titles", []) if t]
        if titles and not any(t.lower()[:20] in text.lower() for t in titles):
            problems.append("name one or two of the titles from <evidence>")
    if intent == "preference_explain" and (stats or {}).get("verdict") == "none":
        words = {w.lower() for label in (stats or {}).get("instead", []) for w in _WORD.findall(label)}
        if words and not any(w in text.lower() for w in words):
            problems.append("say what they watch instead, using <stats>.instead")
    if intent in STRICT_INTENTS:
        # counts are watches, and the stats carry no durations: an invented unit ("32 hours") is a fabrication
        qualifier = _TIME_QUALIFIER.search(text)
        if qualifier:
            problems.append(f"do not say '{qualifier.group(0)}': the numbers cover your whole history")
        if not topic_mentioned(text, (stats or {}).get("topic")):
            problems.append("talk about the topic the user asked about, not another one")
        unit = _TIME_UNIT.search(text)
        if unit and not _TIME_UNIT.search(" ".join(str(t) for t in (stats or {}).get("_titles", []))):
            problems.append(f"answer invents a unit ({unit.group(0)}); counts are watches, not time")
    if intent in NUMBER_INTENTS:
        allowed = exact_numbers(stats) if intent in STRICT_INTENTS else allowed_numbers(stats)
        bad = sorted({m for m in _NUMBER.findall(text) if float(m) not in allowed})
        if bad:
            problems.append("answer contains numbers that are not in <stats>: " + ", ".join(bad[:5]))
    return problems


def filter_citations(cited: list[str], evidence_ids: set[str]) -> tuple[list[str], int]:
    """Unknown cited ids are dropped and counted; they are never a retry reason."""
    kept = [c for c in dict.fromkeys(cited) if c in evidence_ids]
    return kept, len(set(cited)) - len(kept)
