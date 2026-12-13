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
