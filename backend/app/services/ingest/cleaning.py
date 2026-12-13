"""Cleaning rules for Takeout watch-history entries (pure functions)."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Literal
from urllib.parse import parse_qs, urlparse

SUSPICIOUS_RE = re.compile(
    r"(?i)(ignore (all|any|previous)|disregard|system\s*:|assistant\s*:|you are now"
    r"|reveal .*(prompt|key)|api key)")

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_REMOVED_TITLES = {"a video that has been removed", "a private video"}
_MAX_TITLE = 500


def parse_video_id(url: str | None) -> tuple[str | None, bool]:
    if not url or not isinstance(url, str):
        return None, False
    try:
        parsed = urlparse(url)
    except ValueError:
        return None, False
    host = (parsed.hostname or "").lower()
    path = parsed.path or ""
    candidate: str | None = None
    is_short = False
    if host == "youtu.be":
        candidate = path.lstrip("/").split("/")[0]
    elif path.startswith("/shorts/"):
        candidate = path[len("/shorts/"):].split("/")[0]
        is_short = True
    elif path.startswith("/watch"):
        values = parse_qs(parsed.query).get("v")
        candidate = values[0] if values else None
    if candidate and _ID_RE.match(candidate):
        return candidate, is_short
    return None, False


def normalize_title(raw: str) -> str:
    text = re.sub(r"\s+", " ", raw)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cc")
    return text.strip()[:_MAX_TITLE]


def title_norm(title: str) -> str:
    return unicodedata.normalize("NFKC", title).casefold()


def channel_norm(channel: str | None) -> str | None:
    if channel is None:
        return None
    return channel.strip().casefold()


def video_key(video_id: str | None, t_norm: str, c_norm: str | None) -> str:
    if video_id:
        return f"id:{video_id}"
    return f"t:{t_norm}|{c_norm or ''}"


@dataclass
class CleanEvent:
    title: str
    channel: str | None
    video_id: str | None
    is_short: bool
    watched_at: datetime
    is_removed: bool
    source: Literal["youtube", "yt_music"]
    suspicious: bool
    video_key: str | None


@dataclass
class CleanResult:
    events: list[CleanEvent]
    dropped: Counter
    entries_seen: int
    truncated: int

    @property
    def removed_events(self) -> int:
        return sum(1 for e in self.events if e.is_removed)

    @property
    def unique_videos(self) -> int:
        return len({e.video_key for e in self.events if not e.is_removed and e.video_key})


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _channel(entry: dict) -> str | None:
    subtitles = entry.get("subtitles")
    if isinstance(subtitles, list) and subtitles and isinstance(subtitles[0], dict):
        name = subtitles[0].get("name")
        if isinstance(name, str) and name.strip():
            return name.strip()
    return None


def _is_ad(entry: dict, raw: str) -> bool:
    if raw.startswith("Watched ad:"):
        return True
    details = entry.get("details")
    if isinstance(details, list):
        return any(isinstance(d, dict) and d.get("name") == "From Google Ads" for d in details)
    return False


def clean_entries(entries: Iterable[Any], max_events: int) -> CleanResult:
    events: list[CleanEvent] = []
    dropped: Counter = Counter()
    seen: set[tuple[str, datetime]] = set()
    entries_seen = 0
    for entry in entries:
        entries_seen += 1
        if not isinstance(entry, dict):
            dropped["not_an_object"] += 1
            continue
        watched_at = _parse_time(entry.get("time"))
        if watched_at is None:
            dropped["no_time"] += 1
            continue
        raw = entry.get("title", "")
        if not isinstance(raw, str):
            raw = ""
        if not raw.startswith("Watched "):
            dropped["empty_title" if raw.strip() == "Watched" else "not_a_watch"] += 1
            continue
        if _is_ad(entry, raw):
            dropped["ad"] += 1
            continue
        title = normalize_title(raw[len("Watched "):])
        if not title:
            dropped["empty_title"] += 1
            continue
        channel = _channel(entry)
        url = entry.get("titleUrl")
        source: Literal["youtube", "yt_music"] = (
            "yt_music" if entry.get("header") == "YouTube Music" else "youtube")
        suspicious = bool(SUSPICIOUS_RE.search(title))
        if not url or title.casefold() in _REMOVED_TITLES:
            event = CleanEvent(title=title, channel=channel, video_id=None, is_short=False,
                               watched_at=watched_at, is_removed=True, source=source,
                               suspicious=suspicious, video_key=None)
        else:
            video_id, is_short = parse_video_id(url)
            key = video_key(video_id, title_norm(title), channel_norm(channel))
            event = CleanEvent(title=title, channel=channel, video_id=video_id, is_short=is_short,
                               watched_at=watched_at, is_removed=False, source=source,
                               suspicious=suspicious, video_key=key)
        dup_key = (event.video_key or "removed", watched_at)
        if dup_key in seen:
            dropped["duplicate"] += 1
            continue
        seen.add(dup_key)
        events.append(event)
    truncated = 0
    if len(events) > max_events:
        events.sort(key=lambda e: e.watched_at, reverse=True)
        truncated = len(events) - max_events
        events = sorted(events[:max_events], key=lambda e: e.watched_at)
    return CleanResult(events=events, dropped=dropped, entries_seen=entries_seen, truncated=truncated)
