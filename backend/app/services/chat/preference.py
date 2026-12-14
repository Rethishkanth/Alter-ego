"""Preference questions ("do you think I like boxing?"): code decides the verdict, the model only phrases it.

Evidence is counted in SQL (keyword and category matches, plus semantic hits above a high score), the verdict
comes from explicit thresholds, and every verdict has a deterministic template used by the fake LLM and
whenever the real model fails or breaks the guard.
"""
from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from app.services.chat.slots import category_for_topic
from app.services.chat.templates import _join
from app.taxonomy import CATEGORIES, SENSITIVE_CATEGORIES

# ----- verdict thresholds (share = matching watches / all watches) -----
VERDICTS: tuple[str, ...] = ("none", "a_little", "yes", "a_lot")
YES_SHARE = 0.05          # 5% of all watches or more: "yes"
A_LOT_SHARE = 0.15        # 15% or more: "a_lot"
MIN_EVENTS_FOR_YES = 3    # fewer matching watches than this is never more than "a_little"
# A video found only by meaning (no keyword or category match) must score this high to count. It is above
# STRONG_TOP1 (0.50) on purpose: the owner's "boxing" question once matched self-help videos at 0.40-0.50.
SEMANTIC_MIN_SCORE = 0.55
MAX_EXPLAIN_TITLES = 3

OFFER_EXPLAIN = "explain_preference"
OFFER_TEXT = "Want to know why I think that?"


def verdict_for(events: int, share: float) -> str:
    if events <= 0:
        return "none"
    if events < MIN_EVENTS_FOR_YES or share < YES_SHARE:
        return "a_little"
    if share >= A_LOT_SHARE:
        return "a_lot"
    return "yes"


def _stem(word: str) -> str:
    w = word.lower()
    if w.endswith("ing") and len(w) > 5:
        w = w[:-3]
    elif w.endswith("es") and len(w) > 5:
        w = w[:-2]
    elif w.endswith("s") and len(w) > 4:
        w = w[:-1]
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiou":
        w = w[:-1]
    return w


def topic_patterns(topic: str) -> list[str]:
    """Postgres regexes (word start) that every matching title or channel must satisfy."""
    words = [w for w in re.findall(r"[^\W\d_]{3,}", topic.lower()) if w not in {"the", "and", "for", "some"}]
    return [r"\m" + _stem(w) for w in words]


def _via(row: Any, patterns: list[str], category: str | None, extra: list[int]) -> str:
    """Why a video counted: "keyword", "category" or "semantic" (kept for debugging and the report)."""
    hay = f"{row[2]} {row[3] or ''}".lower()
    if patterns and all(re.search(r"\b" + p[2:], hay) for p in patterns):
        return "keyword"
    if category and row[4] == category:
        return "category"
    return "semantic" if row[0] in extra else "other"


def gather_evidence(db: Session, session_id: uuid.UUID, topic: str, overview: dict,
                    semantic: list[dict] | None = None) -> dict:
    """Count what the history says about `topic`. Pure data out; the verdict is computed by the caller."""
    patterns = topic_patterns(topic)
    category = category_for_topic(topic)
    clauses: list[str] = []
    params: dict[str, Any] = {"s": session_id}
    if patterns:
        hay = "(v.title || ' ' || COALESCE(v.channel, ''))"
        parts = []
        for i, rx in enumerate(patterns):
            params[f"rx{i}"] = rx
            parts.append(f"{hay} ~* :rx{i}")
        clauses.append("(" + " AND ".join(parts) + ")")
    if category:
        clauses.append("v.category = :cat")
        params["cat"] = category
    extra = [int(i["video_pk"]) for i in (semantic or []) if i.get("score", 0) >= SEMANTIC_MIN_SCORE
             and i.get("video_pk") is not None and not i.get("suspicious")]
    if extra:
        clauses.append("v.id = ANY(CAST(:extra AS bigint[]))")
        params["extra"] = extra
    rows: list[Any] = []
    if clauses:
        rows = db.execute(sql(
            "SELECT v.id, v.video_id, v.title, v.channel, v.category, v.watch_count, v.last_watched_at "
            "FROM videos v WHERE v.session_id = :s AND NOT v.suspicious AND (" + " OR ".join(clauses) + ") "
            "ORDER BY v.watch_count DESC, v.last_watched_at DESC, v.id"), params).all()
    total = db.execute(sql("SELECT count(*) FROM watch_events WHERE session_id = :s"),
                       {"s": session_id}).scalar_one()
    events = sum(int(r[5]) for r in rows)
    share = round(events / total, 4) if total else 0.0
    chan_counts: dict[str, int] = {}
    for r in rows:
        if r[3]:
            chan_counts[r[3]] = chan_counts.get(r[3], 0) + int(r[5])
    top_channels = [c for c, _ in sorted(chan_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:2]]
    shown = [r for r in rows if r[4] not in SENSITIVE_CATEGORIES][:MAX_EXPLAIN_TITLES]
    titles = [{"video_id": r[1], "title": r[2], "channel": r[3], "watch_count": r[5],
               "last_watched": r[6].date().isoformat(), "category": r[4],
               "via": _via(r, patterns, category, extra)} for r in shown]
    instead = [c["label"] for c in overview.get("top_categories", [])
               if c["key"] not in SENSITIVE_CATEGORIES and c["key"] != "other"][:3]
    return {"topic": topic, "verdict": verdict_for(events, share), "count": events, "videos": len(rows),
            "total": total, "share": share, "share_pct": round(100 * share), "top_channels": top_channels,
            "titles": titles, "instead": instead}


def verdict_stats(ev: dict) -> dict:
    """The small dict the model sees. Numbers here are the only numbers the answer may use."""
    stats = {"mode": "verdict", "topic": ev["topic"], "verdict": ev["verdict"],
             "draft": verdict_text(ev)}
    if ev["verdict"] != "none":
        stats.update(count=ev["count"], share_pct=ev["share_pct"])
    return stats


def explain_stats(ev: dict) -> dict:
    stats: dict[str, Any] = {"mode": "explain", "topic": ev["topic"], "verdict": ev["verdict"],
                             "draft": explain_text(ev), "instead": ev["instead"]}
    if ev["verdict"] != "none":
        stats.update(count=ev["count"], videos=ev["videos"], share_pct=ev["share_pct"],
                     top_channels=ev["top_channels"])
    return stats


# ----- deterministic text -----

_VERDICT_LINES = {
    "none": ["Nope, doesn't look like you're into {t}.", "Nope, I don't see {t} anywhere in what you watch.",
             "Doesn't look like it. {T} isn't really your thing."],
    "a_little": ["Maybe a little. You've watched some {t}, but it's a small part of what you watch.",
                 "A bit, yeah, but {t} is only a small slice of your watching."],
    "yes": ["Yeah, looks like you're into {t}.", "Yeah, I'd say so. {T} shows up quite a bit."],
    "a_lot": ["Oh yeah, {t} is clearly your thing.", "Definitely. {T} is all over your watch history."],
}


def _pick(options: list[str], topic: str) -> str:
    return options[sum(ord(c) for c in topic) % len(options)]


def verdict_text(ev: dict) -> str:
    t = ev["topic"]
    line = _pick(_VERDICT_LINES[ev["verdict"]], t).format(t=t, T=t[:1].upper() + t[1:])
    if ev["verdict"] in ("yes", "a_lot") and ev.get("share_pct"):
        line += f" It's about {ev['share_pct']}% of what you watch."
    return line


def explain_text(ev: dict) -> str:
    t = ev["topic"]
    if ev["verdict"] == "none":
        if ev.get("instead"):
            return f"Mostly {_join(ev['instead'])}, and nothing about {t} in there."
        return f"I just don't see any {t} in your history."
    titles = [f'"{i["title"]}"' for i in ev.get("titles", [])[:MAX_EXPLAIN_TITLES]]
    # same unit as the verdict ("watches"), so the two answers never show two different counts
    count = ev.get("count") or ev["videos"]
    head = (f"That's {count} watch{'' if count == 1 else 'es'} across {ev['videos']} "
            f"{t} video{'' if ev['videos'] == 1 else 's'}")
    if titles:
        return f"{head}, like {_join(titles)}."
    return f"{head}, about {ev['share_pct']}% of what you watch."


def offer_payload(ev: dict, turn_id: uuid.UUID) -> dict:
    return {"type": OFFER_EXPLAIN, "topic": ev["topic"], "turn_id": str(turn_id), "evidence": ev}


def category_label(key: str | None) -> str:
    return CATEGORIES.get(key or "other", "other")
