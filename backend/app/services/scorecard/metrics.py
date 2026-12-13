"""Scorecard metrics: one SQL load, then a pure function that computes every number."""
from __future__ import annotations

import math
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.repo.models import Video, WatchEvent
from app.taxonomy import CATEGORIES, SENSITIVE_CATEGORIES

BINGE_GAP = timedelta(minutes=20)
BINGE_SESSION_MIN = 5
NIGHT_HOURS = frozenset({22, 23, 0, 1, 2, 3, 4})


@dataclass(frozen=True)
class EventRow:
    watched_at: datetime
    video_pk: int | None
    category: str | None
    mood: str | None
    channel: str | None
    source: str | None
    is_short: bool
    title: str | None
    watch_count: int | None
    suspicious: bool


def load_events(db: Session, session_id: uuid.UUID) -> list[EventRow]:
    stmt = (select(WatchEvent.watched_at, WatchEvent.video_pk, Video.category, Video.mood, Video.channel,
                   Video.source, Video.is_short, Video.title, Video.watch_count, Video.suspicious)
            .outerjoin(Video, Video.id == WatchEvent.video_pk)
            .where(WatchEvent.session_id == session_id)
            .order_by(WatchEvent.watched_at, WatchEvent.id))
    return [EventRow(watched_at=r[0], video_pk=r[1], category=r[2], mood=r[3], channel=r[4], source=r[5],
                     is_short=bool(r[6]), title=r[7], watch_count=r[8], suspicious=bool(r[9]))
            for r in db.execute(stmt).all()]


def _zone(tz: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return ZoneInfo("UTC")


def _share(n: int | float, total: int | float) -> float:
    return round(n / total, 4) if total else 0.0


def _mode(counter: Counter) -> int | None:
    if not counter:
        return None
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


def _longest_streak(dates: list) -> int:
    best = run = 0
    prev = None
    for d in sorted(set(dates)):
        run = run + 1 if prev is not None and (d - prev).days == 1 else 1
        best = max(best, run)
        prev = d
    return best


def _binge_runs(times: list[datetime]) -> list[int]:
    runs: list[int] = []
    run = 0
    prev: datetime | None = None
    for t in sorted(times):
        if prev is not None and t - prev <= BINGE_GAP:
            run += 1
        else:
            if run:
                runs.append(run)
            run = 1
        prev = t
    if run:
        runs.append(run)
    return runs


def _entropy(shares: list[float]) -> float:
    h = -sum(p * math.log(p) for p in shares if p > 0)
    return h / math.log(len(CATEGORIES))


def compute_metrics(rows: list[EventRow], tz: str) -> dict:
    zone = _zone(tz)
    events = len(rows)
    local = [r.watched_at.astimezone(zone) for r in rows]
    dates = [t.date() for t in local]
    active_days = len(set(dates))
    span_days = (max(dates) - min(dates)).days + 1 if dates else 0

    cat_counts = Counter(r.category for r in rows if r.category)
    top_categories = [{"key": k, "label": CATEGORIES.get(k, k), "share": _share(n, events),
                       "sensitive": k in SENSITIVE_CATEGORIES}
                      for k, n in sorted(((k, n) for k, n in cat_counts.items() if k != "other"),
                                         key=lambda kv: (-kv[1], kv[0]))[:5]]
    category_mix = [{"key": k, "share": _share(n, events)}
                    for k, n in sorted(cat_counts.items(), key=lambda kv: (-kv[1], kv[0]))]
    categorised = sum(cat_counts.values())
    diversity = round(_entropy([n / categorised for n in cat_counts.values()]), 4) if categorised else 0.0

    chan_counts = Counter(r.channel for r in rows if r.channel)
    top5 = sorted(chan_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    mood_counts = Counter(r.mood for r in rows if r.mood)

    with_video = [r for r in rows if r.video_pk is not None]
    unique_videos = len({r.video_pk for r in with_video})
    rewatch_ratio = round(1 - unique_videos / len(with_video), 4) if with_video else 0.0

    candidates: dict[int, EventRow] = {}
    for r in with_video:
        if not r.suspicious and r.video_pk not in candidates and r.title is not None:
            candidates[r.video_pk] = r
    best = sorted(candidates.values(), key=lambda r: (-(r.watch_count or 0), r.title or ""))
    most_rewatched = ({"title": best[0].title, "watch_count": best[0].watch_count or 0}
                      if best else None)

    hours = Counter(t.hour for t in local)
    weekdays = Counter(t.weekday() for t in local)
    runs = _binge_runs([r.watched_at for r in rows])

    return {
        "events": events,
        "unique_videos": unique_videos,
        "unique_channels": len(chan_counts),
        "span_days": span_days,
        "active_days": active_days,
        "per_active_day": round(events / active_days, 1) if active_days else 0.0,
        "top_categories": top_categories,
        "category_mix": category_mix,
        "top_channels": [{"name": name, "events": n} for name, n in top5],
        "night_share": _share(sum(n for h, n in hours.items() if h in NIGHT_HOURS), events),
        "peak_hour": _mode(hours),
        "peak_weekday": _mode(weekdays),
        "hour_histogram": [hours.get(h, 0) for h in range(24)],
        "longest_binge": max(runs, default=0),
        "binge_sessions": sum(1 for n in runs if n >= BINGE_SESSION_MIN),
        "longest_streak_days": _longest_streak(dates),
        "rewatch_ratio": rewatch_ratio,
        "most_rewatched": most_rewatched,
        "loyalty": _share(sum(n for _, n in top5), events),
        "diversity": diversity,
        "mood_mix": [{"key": k, "share": _share(n, events)}
                     for k, n in sorted(mood_counts.items(), key=lambda kv: (-kv[1], kv[0]))],
        "music_share": _share(sum(1 for r in rows if r.source == "yt_music"), events),
        "shorts_share": _share(sum(1 for r in rows if r.is_short), events),
    }
