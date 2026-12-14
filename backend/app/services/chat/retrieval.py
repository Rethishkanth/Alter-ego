"""Vector retrieval over the session's unique videos (pgvector, cosine) with score thresholds."""
from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.providers.embeddings import Embedder
from app.services.chat.slots import Filters
from app.services.chat.tools import video_where
from app.taxonomy import CATEGORIES, CATEGORY_SYNONYMS

_PREFIX = re.compile(r"(?i)^(do|did|have|am|was) i (ever )?(watch|see|like|enjoy)\b")
_FILLER = re.compile(r"(?i)\b(videos?|content|stuff|things|youtube|channels?)\b")
# Question scaffolding is removed too: words like "watch" or "what" pull the vector away from the topic.
_PRONOUNS = re.compile(r"(?i)\b(my|me|i|ever|really|much|a lot|what|which|do|does|did|watch|watched|watching|"
                       r"see|seen|tell|about)\b")


def clean_query(text: str) -> str:
    out = _PREFIX.sub(" ", text)
    out = _FILLER.sub(" ", out)
    out = _PRONOUNS.sub(" ", out)
    out = re.sub(r"\s+", " ", out).strip(" ?!.,;:")
    out = out.strip()
    return out or text


def expand_topic(query: str, category: str | None) -> str:
    """A bare topic word ("workout") is matched to the "Topic: <label>" part of the embedded text.
    Queries with other words are left alone, so unrelated questions stay below the thresholds."""
    if not category or category not in CATEGORIES:
        return query
    label = CATEGORIES[category]
    known = {w.lower() for w in CATEGORY_SYNONYMS.get(category, [])}
    known |= set(re.findall(r"\w+", label.lower())) | set(re.findall(r"\w+", category.replace("_", " ")))
    words = re.findall(r"[\w-]+", query.lower())
    if words and all(w in known for w in words):
        return f"{query}. Topic: {label}"
    return query


def apply_thresholds(candidates: list[dict], s: Settings) -> dict:
    """Pure: candidates are sorted best first, each with `score` and `channel`."""
    top1 = candidates[0]["score"] if candidates else None
    kept = [c for c in candidates if c["score"] >= s.MIN_ITEM_SCORE]
    if not kept or kept[0]["score"] < s.MIN_TOP1_SCORE:
        return {"items": [], "top1": top1, "kept": 0, "grounding": "none"}
    best = kept[0]["score"]
    items: list[dict] = []
    per_channel: dict[str, int] = {}
    for c in kept:
        if c["score"] < best - s.RELATIVE_CUTOFF:
            break
        chan = (c.get("channel") or "").casefold()
        if chan and per_channel.get(chan, 0) >= s.MAX_PER_CHANNEL:
            continue
        per_channel[chan] = per_channel.get(chan, 0) + 1
        items.append(c)
        if len(items) >= s.FINAL_K:
            break
    grounding = "strong" if best >= s.STRONG_TOP1 and len(items) >= 2 else "weak"
    return {"items": items, "top1": top1, "kept": len(items), "grounding": grounding}


def _vector_literal(vec: Any) -> str:
    return "[" + ",".join(f"{float(x):.6f}" for x in vec) + "]"


def search_videos(db: Session, session_id: uuid.UUID, embedder: Embedder, query: str, filters: Filters,
                  s: Settings, tz: str = "UTC") -> dict:
    vec = embedder.embed([expand_topic(clean_query(query), filters.get("category"))])[0]
    where, params = video_where(filters, session_id, tz)
    rows = db.execute(sql(
        "SELECT v.id, v.video_id, v.title, v.channel, v.category, v.watch_count, v.last_watched_at, "
        "v.suspicious, (v.embedding <=> CAST(:q AS halfvec)) AS dist FROM videos v "
        "WHERE v.session_id = :s AND v.embedding IS NOT NULL AND v.embed_model = :model "
        f"AND v.embed_version = :ver{where} ORDER BY v.embedding <=> CAST(:q AS halfvec) LIMIT :k"),
        {**params, "q": _vector_literal(vec), "model": embedder.model_id, "ver": s.EMBED_VERSION,
         "k": s.CANDIDATE_K}).all()
    candidates = [{"video_pk": r[0], "video_id": r[1], "title": r[2], "channel": r[3], "category": r[4],
                   "watch_count": r[5], "last_watched": r[6].date().isoformat(), "suspicious": r[7],
                   "score": round(1.0 - float(r[8]), 4)} for r in rows]
    return apply_thresholds(candidates, s)


_STOP = {"about", "tell", "what", "which", "that", "this", "with", "have", "does", "from", "your", "show",
         "when", "were", "there", "some", "any", "the", "and", "for", "you", "are", "was", "did", "who",
         "how"}


def _content_stems(query: str) -> set[str]:
    words = re.findall(r"[^\W\d_]{3,}", clean_query(query).lower())
    stems = set()
    for w in words:
        if w in _STOP:
            continue
        stems.add(w[:-3] if w.endswith("ing") and len(w) > 5 else w[:-1] if w.endswith("s") and len(w) > 4
                  else w)
    return stems


def relevance_gate(query: str, items: list[dict], s: Settings) -> list[dict]:
    """Drop neighbours that do not answer the question: kept only with a shared content word in the
    title, channel or topic, or a score above `s.RELEVANCE_SCORE`. Use only when the query has no filters
    (a category, channel, date or hour filter already makes every item relevant)."""
    stems = _content_stems(query)
    if not stems:
        return items
    kept = []
    for it in items:
        hay = f"{it.get('title', '')} {it.get('channel') or ''}".lower()
        # whole word or the word plus a short suffix ("art" keeps "Art" and "arts", never "Smart")
        if it["score"] >= s.RELEVANCE_SCORE or any(re.search(rf"\b{re.escape(stem)}\w{{0,3}}\b", hay)
                                                   for stem in stems):
            kept.append(it)
    return kept


def regrade(items: list[dict], s: Settings) -> str:
    if not items:
        return "none"
    best = max(i["score"] for i in items)
    return "strong" if best >= s.STRONG_TOP1 and len(items) >= 2 else "weak"
