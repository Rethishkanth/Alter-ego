"""Filter slots extracted from the question text. Pure: no DB, no clock (the anchor is passed in)."""
from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from typing import TypedDict
from zoneinfo import ZoneInfo

from app.taxonomy import CATEGORIES, CATEGORY_SYNONYMS, MOODS


class Filters(TypedDict, total=False):
    category: str
    channel: str
    mood: str
    date_from: datetime
    date_to: datetime
    hours: tuple[int, int]
    weekdays: list[int]


_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
           "october", "november", "december"]
_MONTH_ALIASES = {name[:3]: i + 1 for i, name in enumerate(_MONTHS)} | {"sept": 9}
_MONTH_ALIASES |= {name: i + 1 for i, name in enumerate(_MONTHS)}
_MONTH_RX = "|".join(sorted(_MONTH_ALIASES, key=len, reverse=True))

_IN_YEAR = re.compile(r"(?i)\bin (\d{4})\b")
_IN_MONTH = re.compile(rf"(?i)\bin ({_MONTH_RX})\b(?:,? (\d{{4}})\b)?")
_SINCE_MONTH = re.compile(rf"(?i)\bsince ({_MONTH_RX})\b(?:,? (\d{{4}})\b)?")
_RELATIVE = re.compile(r"(?i)\b(today|yesterday|(?:last|this) (?:week|month|year))\b")
_HOURS = [
    (re.compile(r"(?i)\b(?:at night|late night)\b"), (22, 4)),
    (re.compile(r"(?i)\bmornings?\b"), (5, 11)),
    (re.compile(r"(?i)\bafternoons?\b"), (12, 16)),
    (re.compile(r"(?i)\bevenings?\b"), (17, 21)),
]
_WEEKEND = re.compile(r"(?i)\bweekends?\b")
_WEEKDAY = re.compile(r"(?i)\bweekdays?\b")


def _midnight(d: date, tz: ZoneInfo) -> datetime:
    return datetime.combine(d, time.min, tzinfo=tz)


def _month_start(year: int, month: int) -> date:
    return date(year, month, 1)


def _next_month(d: date) -> date:
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def _phrase_rx(phrase: str) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)", re.IGNORECASE)


def _category(text: str) -> str | None:
    best: tuple[int, str] | None = None
    candidates: list[tuple[str, str]] = []
    for key, words in CATEGORY_SYNONYMS.items():
        candidates.extend((key, w) for w in words)
    for key, label in CATEGORIES.items():
        if key == "other":
            continue
        candidates.append((key, key.replace("_", " ")))
        candidates.append((key, label))
    for key, phrase in candidates:
        m = _phrase_rx(phrase).search(text)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), key)
    return best[1] if best else None


def _time_window(text: str, tz: ZoneInfo, anchor_day: date) -> tuple[datetime | None, datetime | None]:
    m = _IN_MONTH.search(text)
    if m:
        month = _MONTH_ALIASES[m.group(1).lower()]
        if m.group(2):
            year = int(m.group(2))
        else:
            year = anchor_day.year - (1 if month > anchor_day.month else 0)
        start = _month_start(year, month)
        return _midnight(start, tz), _midnight(_next_month(start), tz)
    m = _IN_YEAR.search(text)
    if m:
        year = int(m.group(1))
        return _midnight(date(year, 1, 1), tz), _midnight(date(year + 1, 1, 1), tz)
    m = _SINCE_MONTH.search(text)
    if m:
        month = _MONTH_ALIASES[m.group(1).lower()]
        if m.group(2):
            year = int(m.group(2))
        else:
            year = anchor_day.year - (1 if month > anchor_day.month else 0)
        return _midnight(_month_start(year, month), tz), None
    m = _RELATIVE.search(text)
    if m:
        word = m.group(1).lower()
        if word == "today":
            return _midnight(anchor_day, tz), _midnight(anchor_day + timedelta(days=1), tz)
        if word == "yesterday":
            return _midnight(anchor_day - timedelta(days=1), tz), _midnight(anchor_day, tz)
        which, unit = word.split()
        if unit == "week":
            monday = anchor_day - timedelta(days=anchor_day.weekday())
            if which == "last":
                monday -= timedelta(days=7)
            return _midnight(monday, tz), _midnight(monday + timedelta(days=7), tz)
        if unit == "month":
            start = _month_start(anchor_day.year, anchor_day.month)
            if which == "last":
                start = _month_start(start.year - (start.month == 1), (start.month - 2) % 12 + 1)
            return _midnight(start, tz), _midnight(_next_month(start), tz)
        year = anchor_day.year - (1 if which == "last" else 0)
        return _midnight(date(year, 1, 1), tz), _midnight(date(year + 1, 1, 1), tz)
    return None, None


def extract_filters(text: str, *, channels_norm: set[str], tz: str, anchor: datetime) -> Filters:
    zone = ZoneInfo(tz)
    anchor_day = anchor.astimezone(zone).date()
    out: Filters = {}
    start, end = _time_window(text, zone, anchor_day)
    if start is not None:
        out["date_from"] = start
    if end is not None:
        out["date_to"] = end
    for rx, hours in _HOURS:
        if rx.search(text):
            out["hours"] = hours
            break
    if _WEEKEND.search(text):
        out["weekdays"] = [5, 6]
    elif _WEEKDAY.search(text):
        out["weekdays"] = [0, 1, 2, 3, 4]
    category = _category(text)
    if category:
        out["category"] = category
    synonyms = {w for words in CATEGORY_SYNONYMS.values() for w in words}
    for key in MOODS:
        if key not in synonyms and _phrase_rx(key).search(text):
            out["mood"] = key
            break
    for chan in sorted(channels_norm, key=len, reverse=True):
        if chan and _phrase_rx(chan).search(text):
            out["channel"] = chan
            break
    return out


# ----- preference topic ("do you think I like boxing?") -----

_APOS = str.maketrans({"’": "'", "‘": "'"})
_LIKE = (r"(?:like|love|enjoy|dig|prefer|am into|'m into|am interested in|'m interested in|am a fan of|"
         r"'m a fan of|would like|'d like|would enjoy|'d enjoy|would love|would be into|am keen on|"
         r"'m keen on|am big on|watch)")
_PREF_PATTERNS = [
    re.compile(rf"(?i)\b(?:do|would|did) you (?:think|reckon|guess|say|believe|figure) (?:that )?i"
               rf"(?:'d| would| will)?(?: really| actually| even)? {_LIKE}\s+(?P<t>[^?!.]+)"),
    re.compile(r"(?i)\b(?:am|was) i (?:really |actually |even |kind of |secretly )?(?:into|interested in|"
               r"a fan of|keen on|big on)\s+(?P<t>[^?!.]+)"),
    re.compile(r"(?i)\bam i (?:a|an) (?P<t>[^?!.]+?) (?:person|fan|guy|type|kind of person)\b"),
    re.compile(r"(?i)\bwould i (?:like|enjoy|love|be into|get into|be interested in)\s+(?P<t>[^?!.]+)"),
    re.compile(r"(?i)\bis (?P<t>[^?!.]+?) (?:my thing|(?:something|a thing) (?:i would|i'd) "
               r"(?:like|enjoy|love|be into)|for me)\b"),
    re.compile(r"(?i)\bwhat do you think (?:about|of) my (?P<t>[^?!.]+?) (?:taste|vibe|preferences?)\b"),
    re.compile(r"(?i)\b(?:wrong|weird|strange|bad|odd|silly|okay|ok|normal) (?:that|if|for me to|to) (?:i )?"
               r"(?:like|love|enjoy|watch|am into|'m into)\s+(?P<t>[^?!.]+)"),
    re.compile(r"(?i)\bmy taste in (?P<t>[^?!.]+)"),
    re.compile(r"(?i)\bdo i (?:like|enjoy|love) (?P<t>[^?!.]+)"),
]
_TAIL_WORDS = (r"most|best|or not|or what|too|at all|much|so much|very much|a lot|a lot lately|a bit|"
               r"a little|really|then|though|lately|recently|honestly|truly|actually|basically|generally|"
               r"overall|these days|nowadays|anymore|ever|now|today|tonight|currently|at the moment|"
               r"all the time|right now|"
               r"at night|in the morning|in the evening|this (?:week|month|year)|last (?:week|month|year)|"
               r"i guess|i think|i bet|right|huh|eh|lol|please|to me|of mine|for sure|by any chance")
_TOPIC_TAIL = re.compile(rf"(?i)[\s,;:-]+(?:{_TAIL_WORDS})$")
_TOPIC_HEAD = re.compile(r"(?i)^(?:the|a|an|my|our|some|any|this|that|these|those|too much|too many|so much|"
                         r"so many|a lot of|lots of|plenty of|loads of|much|many|lot of|to watch|watching|"
                         r"to see|going to|"
                         r"doing|"
                         r"playing|really|actually|honestly)(?:\s+|$)")
# A ranking or frequency question is a stats question, wherever the word sits in the message.
_RANKING = re.compile(r"(?i)\b(?:most|least|best|worst|top|favou?rite|favs?|often|frequent\w*|popular|"
                      r"played|watched most|main|biggest)\b")
_STOP_TOPIC_WORDS = {"the", "a", "an", "my", "our", "some", "any", "this", "that", "these", "those", "good",
                     "bad", "nice", "kind", "sort", "type", "person", "people", "thing", "things",
                     "one", "ones",
                     "so", "too",
                     "very", "really", "much", "many", "lot", "lots", "little", "bit", "more", "less", "it"}
# "am I a good/boring/kind person?" is about character, not taste: not a topic
_CHARACTER_WORDS = {
    "good", "bad", "nice", "boring", "kind", "mean", "weird", "normal", "smart", "stupid", "lazy", "happy",
    "sad", "strange", "funny", "cool", "terrible", "awful", "great", "decent", "horrible", "selfish",
    "lonely",
    "interesting", "dumb", "clever", "fun", "evil", "worthless", "healthy", "productive", "unproductive",
    "serious", "creative"}
_TOPIC_FILLER = re.compile(r"(?i)\b(?:videos?|content|stuff|things?|clips?|channels?|shows?)\b")
_GENERIC_TOPICS = {"most", "least", "best", "worst", "more", "less", "much", "many", "lot", "it", "that",
                   "this", "those", "them", "anything", "everything", "something", "stuff",
                   "things", "videos", "you", "me", "my", "movies and stuff"}
_SENSITIVE_TOPIC = re.compile(r"(?i)\b(?:depress\w*|anxi\w*|lonel\w*|sad|suicid\w*|addict\w*|harm\w*|"
                              r"mental\w*|die|death|kill\w*|hate)\b")
_COMPOUND = re.compile(r"(?i)\b(?:more than|less than|vs\.?|versus|or)\b")


def extract_preference_topic(message: str) -> str | None:
    """The topic of an opinion/preference question about the user's taste, or None."""
    text = message.translate(_APOS)
    if _RANKING.search(text):
        return None
    for rx in _PREF_PATTERNS:
        m = rx.search(text)
        if not m:
            continue
        topic = m.group("t").split(",")[0].strip(" \t;:\"'")
        for _ in range(6):  # peel stacked tails and heads ("boxing or not at all", "too much gaming")
            before = topic
            topic = _TOPIC_TAIL.sub("", topic).strip()
            topic = _TOPIC_HEAD.sub("", topic).strip()
            if topic == before:
                break
        topic = _TOPIC_FILLER.sub(" ", topic)
        topic = re.sub(r"\s+", " ", topic).strip(" ,;:\"'")
        words = topic.split()
        if (not topic or topic.lower().startswith("to ")
                or all(w.lower() in _CHARACTER_WORDS for w in words)
                or all(w.lower() in _STOP_TOPIC_WORDS for w in words)
                or topic.lower() in _GENERIC_TOPICS or len(words) > 4
                or _SENSITIVE_TOPIC.search(topic) or _COMPOUND.search(topic)):
            continue
        return topic.lower()
    return None


_NARROW_TOPICS = {"yoga", "running", "crypto", "stocks", "election", "memes"}


def category_for_topic(topic: str) -> str | None:
    """A category key when the whole topic is a known category word ("coding", "games"), else None."""
    if set(re.findall(r"[\w-]+", topic.lower())) & _NARROW_TOPICS:
        return None  # "yoga" is one kind of fitness: only keyword matches may count it
    key = _category(topic)
    if not key:
        return None
    known = {w.lower() for w in CATEGORY_SYNONYMS.get(key, [])}
    known |= set(re.findall(r"[\w-]+", CATEGORIES[key].lower()))
    known |= set(re.findall(r"\w+", key.replace("_", " ")))
    words = re.findall(r"[\w-]+", topic.lower())
    return key if words and all(w in known for w in words) else None
