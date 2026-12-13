"""SQL stats tools. The session id always comes from the caller, never from the model.

Every function takes (db, session_id, tz, ...) and returns plain dicts and lists.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from app.services.chat.slots import Filters
from app.taxonomy import CATEGORIES

_LOCAL = "(e.watched_at AT TIME ZONE :tz)"
_EVENTS = "FROM watch_events e LEFT JOIN videos v ON v.id = e.video_pk WHERE e.session_id = :s"
_MAX_LIMIT = 10


def time_conditions(filters: Filters) -> tuple[list[str], dict[str, Any]]:
    """Conditions on the watch event alias `e` (date, hour, weekday)."""
    conds: list[str] = []
    params: dict[str, Any] = {}
    if "date_from" in filters:
        conds.append("e.watched_at >= :date_from")
        params["date_from"] = filters["date_from"]
    if "date_to" in filters:
        conds.append("e.watched_at < :date_to")
        params["date_to"] = filters["date_to"]
    if "hours" in filters:
        start, end = filters["hours"]
        hour = f"extract(hour FROM {_LOCAL})"
        conds.append(f"({hour} BETWEEN :h_start AND :h_end)" if start <= end
                     else f"({hour} >= :h_start OR {hour} <= :h_end)")
        params["h_start"], params["h_end"] = start, end
    if "weekdays" in filters:
        conds.append(f"(extract(isodow FROM {_LOCAL})::int - 1) = ANY(CAST(:weekdays AS int[]))")
        params["weekdays"] = list(filters["weekdays"])
    return conds, params


def video_conditions(filters: Filters) -> tuple[list[str], dict[str, Any]]:
    """Conditions on the video alias `v` (category, channel, mood)."""
    conds: list[str] = []
    params: dict[str, Any] = {}
    for key, column in (("category", "v.category"), ("channel", "v.channel_norm"), ("mood", "v.mood")):
        if key in filters:
            conds.append(f"{column} = :{key}")
            params[key] = filters[key]  # type: ignore[literal-required]
    return conds, params


def events_where(filters: Filters, session_id: uuid.UUID, tz: str) -> tuple[str, dict[str, Any]]:
    tconds, tparams = time_conditions(filters)
    vconds, vparams = video_conditions(filters)
    where = "".join(f" AND {c}" for c in [*vconds, *tconds])
    return where, {"s": session_id, "tz": tz, **tparams, **vparams}


def video_where(filters: Filters, session_id: uuid.UUID, tz: str) -> tuple[str, dict[str, Any]]:
    """Conditions on videos `v`; date/hour/weekday filters go through EXISTS on watch_events."""
    tconds, tparams = time_conditions(filters)
    vconds, vparams = video_conditions(filters)
    parts = list(vconds)
    if tconds:
        parts.append("EXISTS (SELECT 1 FROM watch_events e WHERE e.video_pk = v.id AND "
                     + " AND ".join(tconds) + ")")
    where = "".join(f" AND {c}" for c in parts)
    return where, {"s": session_id, "tz": tz, **tparams, **vparams}


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def count_events(db: Session, session_id: uuid.UUID, tz: str, filters: Filters,
                 text: str | None = None) -> dict:
    where, params = events_where(filters, session_id, tz)
    if text:
        where += " AND v.title ILIKE :txt"
        params["txt"] = _like(text)
    count = db.execute(sql(f"SELECT count(*) {_EVENTS}{where}"), params).scalar_one()
    total = db.execute(sql("SELECT count(*) FROM watch_events WHERE session_id = :s"),
                       {"s": session_id}).scalar_one()
    rows = db.execute(sql(
        f"SELECT v.video_id, v.title, v.channel, count(*) AS n {_EVENTS}{where} AND v.id IS NOT NULL "
        "AND NOT v.suspicious GROUP BY v.id ORDER BY n DESC, v.id LIMIT 3"), params).all()
    return {"count": count, "total": total, "share": round(count / total, 4) if total else 0.0,
            "examples": [{"video_id": r[0], "title": r[1], "channel": r[2]} for r in rows]}


_DIM = {"channel": "v.channel_norm", "category": "v.category", "mood": "v.mood"}


def top_items(db: Session, session_id: uuid.UUID, tz: str,
              dimension: Literal["channel", "category", "mood", "video"], filters: Filters,
              limit: int = 5) -> list[dict]:
    limit = max(1, min(limit, _MAX_LIMIT))
    total = db.execute(sql("SELECT count(*) FROM watch_events WHERE session_id = :s"),
                       {"s": session_id}).scalar_one()
    if dimension == "video":
        where, params = video_where(filters, session_id, tz)
        rows = db.execute(sql(
            "SELECT v.title, v.watch_count FROM videos v WHERE v.session_id = :s AND NOT v.suspicious"
            f"{where} ORDER BY v.watch_count DESC, v.last_watched_at DESC, v.id LIMIT :lim"),
            {**params, "lim": limit}).all()
        return [{"key": t, "events": n, "share": round(n / total, 4) if total else 0.0}
                for t, n in rows]
    where, params = events_where(filters, session_id, tz)
    matching = db.execute(sql(f"SELECT count(*) {_EVENTS}{where}"), params).scalar_one()
    col = _DIM[dimension]
    extra = f" AND {col} IS NOT NULL" + (" AND v.category <> 'other'" if dimension == "category" else "")
    key_expr = "min(v.channel)" if dimension == "channel" else col
    rows = db.execute(sql(f"SELECT {key_expr}, count(*) AS n {_EVENTS}{where}{extra} GROUP BY {col} "
                          "ORDER BY n DESC, 1 LIMIT :lim"), {**params, "lim": limit}).all()
    return [{"key": k, "events": n, "share": round(n / matching, 4) if matching else 0.0}
            for k, n in rows]


_BY = {
    "hour": f"extract(hour FROM {_LOCAL})::int",
    "weekday": f"(extract(isodow FROM {_LOCAL})::int - 1)",
    "month": f"to_char({_LOCAL}, 'YYYY-MM')",
}


def time_breakdown(db: Session, session_id: uuid.UUID, tz: str, by: Literal["hour", "weekday", "month"],
                   filters: Filters) -> list[dict]:
    where, params = events_where(filters, session_id, tz)
    rows = db.execute(sql(f"SELECT {_BY[by]} AS b, count(*) AS n {_EVENTS}{where} GROUP BY 1 ORDER BY 1"),
                      params).all()
    return [{"bucket": b, "events": n} for b, n in rows]


def _period_counts(db: Session, session_id: uuid.UUID, tz: str, dimension: str,
                   window: tuple[datetime, datetime]) -> tuple[dict[str, int], int]:
    col = _DIM[dimension]
    key_expr = "min(v.channel)" if dimension == "channel" else col
    params = {"s": session_id, "tz": tz, "t0": window[0], "t1": window[1]}
    base = f"{_EVENTS} AND e.watched_at >= :t0 AND e.watched_at < :t1"
    total = db.execute(sql(f"SELECT count(*) {base}"), params).scalar_one()
    extra = f" AND {col} IS NOT NULL" + (" AND v.category <> 'other'" if dimension == "category" else "")
    rows = db.execute(sql(f"SELECT {key_expr}, count(*) {base}{extra} GROUP BY {col}"), params).all()
    return {k: n for k, n in rows}, total


def compare_periods(db: Session, session_id: uuid.UUID, tz: str,
                    dimension: Literal["category", "channel", "mood"], a: tuple[datetime, datetime],
                    b: tuple[datetime, datetime], limit: int = 5) -> dict:
    limit = max(1, min(limit, _MAX_LIMIT))
    counts_a, total_a = _period_counts(db, session_id, tz, dimension, a)
    counts_b, total_b = _period_counts(db, session_id, tz, dimension, b)
    rows = []
    for key in sorted(set(counts_a) | set(counts_b)):
        sa = counts_a.get(key, 0) / total_a if total_a else 0.0
        sb = counts_b.get(key, 0) / total_b if total_b else 0.0
        rows.append({"key": key, "a_share": round(sa, 4), "b_share": round(sb, 4),
                     "delta": round(sb - sa, 4)})
    increases = sorted((r for r in rows if r["delta"] > 0), key=lambda r: (-r["delta"], r["key"]))[:limit]
    decreases = sorted((r for r in rows if r["delta"] < 0), key=lambda r: (r["delta"], r["key"]))[:limit]
    return {"a_total": total_a, "b_total": total_b, "increases": increases, "decreases": decreases,
            "thin_data": total_a < 20 or total_b < 20}


def absent_categories(db: Session, session_id: uuid.UUID, tz: str, max_share: float = 0.01) -> list[str]:
    total = db.execute(sql("SELECT count(*) FROM watch_events WHERE session_id = :s"),
                       {"s": session_id}).scalar_one()
    rows = db.execute(sql(f"SELECT v.category, count(*) {_EVENTS} AND v.category IS NOT NULL "
                          "GROUP BY 1"), {"s": session_id}).all()
    counts = dict(rows)
    return [key for key in CATEGORIES if key != "other"
            and (counts.get(key, 0) / total if total else 0.0) < max_share]
