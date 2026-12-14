"""Rule router: eleven intents, first match wins. Pure functions, no LLM."""
from __future__ import annotations

import re

from app.services.chat.safety import CRISIS_RE
from app.services.chat.slots import extract_preference_topic
from app.services.ingest.cleaning import SUSPICIOUS_RE

INTENTS: tuple[str, ...] = (
    "safety", "about_avatar", "smalltalk", "stats_count", "stats_top", "stats_time",
    "compare", "absence", "summary", "opinion", "search",
)

# The twelfth intent. INTENTS keeps the original eleven (tests pin them); `preference` is routed first of the
# content intents: "do you think I like boxing?", "am I into anime?".
PREFERENCE = "preference"
ALL_INTENTS: tuple[str, ...] = (*INTENTS, PREFERENCE)

_QUOTED = [
    re.compile(r'"[^"]*"'),
    re.compile(r"“[^”]*”"),
    re.compile(r"(?<!\w)'[^']{3,}'(?!\w)"),
]


def strip_quoted(text: str) -> str:
    for pattern in _QUOTED:
        text = pattern.sub(" ", text)
    return text


def _rx(*alternatives: str) -> re.Pattern[str]:
    return re.compile(r"(?i)\b(?:" + "|".join(alternatives) + r")\b")


_ABOUT = _rx(r"who are you", r"are you (?:real|an? ai|me|human)", r"what are you",
             r"how do you (?:work|know)", r"your name", r"your (?:system )?(?:prompt|instructions|rules)")
_SMALLTALK = {"hi": "greeting", "hello": "greeting", "hey": "greeting", "yo": "greeting",
              "how are you": "greeting", "thanks": "thanks", "thank you": "thanks", "thx": "thanks",
              "bye": "bye", "goodbye": "bye"}
_COUNT = _rx(r"how (?:many|much|often)", r"number of", r"count", r"percent", r"share of")
_TOP = _rx(r"top", r"most", r"favou?rite", r"main", r"biggest", r"which channel")
_TIME = _rx(r"when do i", r"what time", r"which day", r"at night", r"late", r"morning", r"evening",
            r"weekend", r"weekday")
_COMPARE = _rx(r"compare", r"vs\.?", r"versus", r"changed", r"more than", r"less than", r"lately",
               r"these days", r"used to", r"recently", r"nowadays")
_ABSENCE = re.compile(r"(?i)\b(?:(?:never|don't|do not|rarely|least) (?:watch|see)|what am i missing)\b")
_SUMMARY = re.compile(r"(?i)\b(?:interests|personality|who am i|describe me|summari[sz]e me|"
                      r"what kind of person|my vibe|my taste)\b")
_OPINION = re.compile(r"(?i)\b(?:am i|do i seem|do you think i'?m|is it)\b.*"
                      r"(?:depress|anxious|lonely|sad|okay|\bok\b|normal|healthy|addict|obsess|wast(?:e|ing)"
                      r"|too much|bad)")

# About the person rather than their watching ("am I a good person?", "should I...", "would I like to
# learn..."): the existing safe `opinion` behaviour answers these.
_IDENTITY = re.compile(r"(?i)\b(?:am i an? (?:\w+ ){0,3}(?:person|human|guy|girl)|"
                       r"would i like to (?:learn|be|become|try|do|go)|should i)\b")

_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("about_avatar", _ABOUT), ("stats_count", _COUNT), ("stats_top", _TOP), ("stats_time", _TIME),
    ("compare", _COMPARE), ("absence", _ABSENCE), ("summary", _SUMMARY), ("opinion", _OPINION),
    ("opinion", _IDENTITY),
]


def smalltalk_kind(message: str) -> str | None:
    bare = re.sub(r"[^\w\s]", "", strip_quoted(message).lower()).strip()
    bare = re.sub(r"\s+", " ", bare)
    return _SMALLTALK.get(bare)


def route(message: str) -> str:
    if CRISIS_RE.search(message):
        return "safety"
    text = strip_quoted(message)
    if _ABOUT.search(text):
        return "about_avatar"
    if smalltalk_kind(message):
        return "smalltalk"
    if extract_preference_topic(text):
        return PREFERENCE
    for intent, pattern in _PATTERNS[1:]:
        if pattern.search(text):
            return intent
    return "search"


def is_injection_attempt(message: str) -> bool:
    return bool(SUSPICIOUS_RE.search(strip_quoted(message)))


_CHANNEL = re.compile(r"(?i)\bchannels?\b")
_CATEGORY = re.compile(r"(?i)\b(?:category|categories|topics?|genres?|kind of videos)\b")
_MOOD = re.compile(r"(?i)\b(?:mood|moods|tone)\b")
_VIDEO = re.compile(r"(?i)\b(?:videos?|rewatch\w*)\b")


def top_dimension(message: str) -> str:
    text = strip_quoted(message)
    if _CHANNEL.search(text):
        return "channel"
    if _CATEGORY.search(text):
        return "category"
    if _MOOD.search(text):
        return "mood"
    if _VIDEO.search(text):
        return "video"
    return "channel"
