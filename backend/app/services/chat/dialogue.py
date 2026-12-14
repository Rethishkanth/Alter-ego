"""Dialogue state helpers: answers to the twin's offer ("yes", "nah") and repairs ("that's not my question").

Pure functions, no database and no model.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_PUNCT = re.compile(r"[^\w\s']")
_ACCEPT = {
    "yes", "yeah", "yep", "yup", "ya", "yea", "sure", "ok", "okay", "k", "go on", "go ahead", "why",
    "why not", "tell me", "please", "do it", "go for it", "sure thing", "of course", "definitely",
    "tell me why", "how come", "why do you think so", "why do you think that", "why is that",
    "go on then", "yes please", "sure why not", "please do", "ok sure", "okay sure", "yeah sure",
    "yeah go on", "yeah why", "i want to know", "i wanna know", "explain", "go", "continue",
    "yes tell me", "yeah tell me", "sure tell me", "ok tell me", "why so", "how so",
}
_DECLINE = {
    "no", "nope", "nah", "not now", "skip", "no thanks", "no thank you", "nah im good", "nah i'm good",
    "never mind", "nevermind", "pass", "not really", "it's ok", "its ok", "maybe later", "no need",
    "nothing", "i'm good", "im good", "no it's fine", "no its fine", "nah thanks", "nope thanks",
    "no that's fine", "not interested", "no way", "stop", "dont", "don't",
}


_YES_FAMILY = {"yes", "yeah", "yep", "yup", "sure", "ok", "okay"}
_NO_FAMILY = {"no", "nope", "nah"}
_REQUEST_WORDS = {"what", "how", "which", "who", "when", "where", "do", "does", "did", "can", "could",
                  "should", "would", "is", "are", "am", "about", "and", "but", "that's", "thats", "tell"}


def _bare(message: str) -> str:
    return " ".join(_PUNCT.sub(" ", message.lower().replace("\u2019", "'")).split())


def classify_reply(message: str) -> str:
    """"accept", "decline" or "other" for the user's reply to an open offer.

    Only a short bare reply counts: a known phrase ("sure", "go on", "not now"), or a yes/no word with at
    most two more words, no question mark and no new request ("yeah, what about gaming?" is a new question,
    "No, that's not right." is a complaint)."""
    bare = _bare(message)
    words = bare.split()
    if not words or len(words) > 6:
        return "other"
    if bare in _ACCEPT:
        return "accept"
    if bare in _DECLINE:
        return "decline"
    if "?" in message or len(words) > 3 or any(w in _REQUEST_WORDS for w in words[1:]):
        return "other"
    if words[0] in _YES_FAMILY:
        return "accept"
    if words[0] in _NO_FAMILY:
        return "decline"
    return "other"


_YES_NO_WORDS = {"yes", "yeah", "yep", "yup", "ya", "yea", "sure", "ok", "okay", "no", "nope", "nah"}


def is_bare_yes_no(message: str) -> bool:
    """A plain yes or no ("sure", "nah"), which means nothing when no offer is open."""
    bare = " ".join(_PUNCT.sub(" ", message.lower().replace("’", "'")).split())
    return bool(bare) and len(bare.split()) <= 3 and bare.split()[0] in _YES_NO_WORDS and "?" not in message


_BARE_WHY = {"why", "why not", "how come", "why so", "how so", "tell me why", "why is that", "why is that so",
             "but why", "explain", "explain that"}


def is_bare_why(message: str) -> bool:
    """"why?" on its own: it needs an open offer, or something to point at."""
    return _bare(message) in _BARE_WHY


def is_bare_reply(message: str) -> bool:
    """A bare yes/no/why that must never be rewritten into a question by the model."""
    return is_bare_yes_no(message) or is_bare_why(message) or classify_reply(message) != "other"


# ----- repair -----

_REPAIR = re.compile(
    r"(?i)\b(?:"
    r"that(?:'s| is| was)? not (?:my question|what i (?:asked|said|meant)|the question|even close|"
    r"(?:an )?answer)|"
    r"not what i (?:asked|said|meant)|"
    r"(?:this|that) (?:isn't|is not|wasn't|was not|doesn't|does not) (?:answer|what i)|"
    r"you (?:didn't|did not|haven't|have not|never) (?:even )?(?:answer|get|read)|"
    r"you (?:missed|ignored|dodged) (?:the|my) (?:point|question)|"
    r"answer (?:my|the) (?:actual |real )?question|"
    r"my question (?:is|was)|"
    r"i (?:asked|was asking)|"
    r"(?:that'?s|that is|this is|it'?s) (?:just |totally |completely )?"
    r"(?:not (?:right|correct|true|it)|incorrect)|"
    r"wrong answer|(?:that'?s|that is|this is|it'?s|you'?re|you are) (?:just |totally |completely )?wrong|"
    r"not my question|^\W*(?:no|nope|nah)\W+wrong"
    r")\b")
_RESTATE = re.compile(
    r"(?i)(?:my question (?:is|was)|i (?:asked|was asking)(?: you)?|what i asked (?:is|was))"
    r"[:,]?\s+(?P<q>.+)$")
_INTERROGATIVE = re.compile(r"(?i)^(?:do|does|did|am|are|is|was|were|have|has|how|what|which|when|who|can|"
                            r"could|should|would|will|why|where|isn't|aren't|doesn't|don't|wouldn't)\b")
_LEAD_WORDS = re.compile(r"(?i)^(?:(?:no|nope|nah|but|and|so|well|hmm|ok|okay|yeah|yes)\W+)+")
_LEAD_IN = re.compile(r"(?i)^(?:if|whether|about)\s+")


@dataclass(frozen=True)
class Repair:
    restated: str | None  # the full question the user repeated in the same message, if any


def detect_repair(message: str) -> Repair | None:
    text = message.replace("’", "'")
    sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]
    # a complaint is a statement: "Do you think it's wrong that I like anime?" is an ordinary question
    complaints = [x for x in sentences
                  if _REPAIR.search(x) and not _INTERROGATIVE.search(_LEAD_WORDS.sub("", x))]
    if not complaints:
        return None
    restated = None
    m = _RESTATE.search(text)
    if m:
        q = _LEAD_IN.sub("", m.group("q").strip()).strip()
        if len(q.split()) >= 3 and _INTERROGATIVE.search(q):
            restated = q
    if restated is None and "?" in text:
        # "That's not what I asked. Do you think I like boxing?": the last sentence ending in "?"
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
        for s in reversed(sentences):
            if s.endswith("?") and len(s.split()) >= 3 and _INTERROGATIVE.search(s) and not _REPAIR.search(s):
                restated = s
                break
    return Repair(restated=restated)


def previous_question(history: list[dict]) -> str | None:
    """The latest earlier user message that is a real question (not a repair, "yes" or "no")."""
    for m in reversed(history):
        if m.get("role") != "user":
            continue
        text = str(m.get("text", ""))
        if detect_repair(text) or classify_reply(text) != "other":
            continue
        return text
    return None
