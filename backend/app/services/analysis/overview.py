"""Overview statistics, computed in SQL in the session's time zone (no LLM)."""
from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.timezones import resolve_timezone
from app.taxonomy import CATEGORIES

_BASE = ("FROM watch_events e LEFT JOIN videos v ON v.id = e.video_pk "
         "WHERE e.session_id = :s")
_LOCAL = "(e.watched_at AT TIME ZONE :tz)"

_BY_EXPR = {
    "hour": f"extract(hour FROM {_LOCAL})::int",
    "weekday": f"(extract(isodow FROM {_LOCAL})::int - 1)",
    "month": f"to_char({_LOCAL}, 'YYYY-MM')",
    "category": "v.category",
    "channel": "v.channel",
    "mood": "v.mood",
}
STATS_BY = frozenset(_BY_EXPR)


def get_overview(db: Session, session_id: uuid.UUID, tz: str) -> dict:
    p = {"s": session_id, "tz": resolve_timezone(db, tz)}
    head = db.execute(text(
        f"SELECT count(*), min({_LOCAL}::date), max({_LOCAL}::date), count(DISTINCT {_LOCAL}::date), "
        f"count(*) FILTER (WHERE extract(hour FROM {_LOCAL}) >= 22 OR extract(hour FROM {_LOCAL}) < 5), "
        f"count(*) FILTER (WHERE v.category = 'music'), count(*) FILTER (WHERE v.is_short) {_BASE}"), p).one()
    events, first, last, active_days, night, music, shorts = head
    videos = db.execute(text("SELECT count(*), count(DISTINCT channel_norm) FROM videos "
                             "WHERE session_id = :s"), p).one()

    def share(n: int) -> float:
        return round(n / events, 4) if events else 0.0

    cats = db.execute(text(f"SELECT v.category, count(*) AS n {_BASE} AND v.category IS NOT NULL "
                           "AND v.category <> 'other' GROUP BY 1 ORDER BY n DESC, 1 LIMIT 5"), p).all()
    chans = db.execute(text(f"SELECT min(v.channel), count(*) AS n {_BASE} AND v.channel_norm IS NOT NULL "
                            "GROUP BY v.channel_norm ORDER BY n DESC, 1 LIMIT 5"), p).all()
    moods = db.execute(text(f"SELECT v.mood, count(*) AS n {_BASE} AND v.mood IS NOT NULL "
                            "GROUP BY 1 ORDER BY n DESC, 1"), p).all()
    peak_hour = db.execute(text(f"SELECT extract(hour FROM {_LOCAL})::int AS h, count(*) AS n {_BASE} "
                                "GROUP BY 1 ORDER BY n DESC, 1 LIMIT 1"), p).first()
    peak_wd = db.execute(text(f"SELECT (extract(isodow FROM {_LOCAL})::int - 1) AS d, count(*) AS n {_BASE} "
                              "GROUP BY 1 ORDER BY n DESC, 1 LIMIT 1"), p).first()
    return {
        "events": events, "videos": videos[0], "channels": videos[1],
        "first": first.isoformat() if first else None, "last": last.isoformat() if last else None,
        "active_days": active_days, "per_active_day": round(events / active_days, 2) if active_days else 0.0,
        "top_categories": [{"key": k, "label": CATEGORIES.get(k, k), "share": share(n)} for k, n in cats],
        "top_channels": [{"name": name, "events": n} for name, n in chans],
        "moods": [{"key": k, "share": share(n)} for k, n in moods],
        "night_share": share(night), "peak_hour": peak_hour[0] if peak_hour else None,
        "peak_weekday": peak_wd[0] if peak_wd else None,
        "music_share": share(music), "shorts_share": share(shorts),
    }


def stats_buckets(db: Session, session_id: uuid.UUID, tz: str, by: str,
                  category: str | None = None) -> list[dict]:
    if by not in _BY_EXPR:
        raise ValueError("invalid bucket")
    expr = _BY_EXPR[by]
    extra = " AND v.category = :cat" if category else ""
    params = {"s": session_id, "tz": resolve_timezone(db, tz)}
    if category:
        params["cat"] = category
    rows = db.execute(text(f"SELECT {expr} AS k, count(*) AS n {_BASE}{extra} GROUP BY 1 ORDER BY "
                           + ("1" if by in ("hour", "weekday", "month") else "n DESC, 1")), params).all()
    return [{"key": k, "events": n} for k, n in rows if k is not None]
