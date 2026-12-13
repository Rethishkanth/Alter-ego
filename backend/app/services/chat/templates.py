"""Deterministic answers built only from tool output (LLM down, guard failed, or nothing found)."""
from __future__ import annotations

from app.taxonomy import CATEGORIES, SENSITIVE_CATEGORIES


def _join(items: list[str]) -> str:
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _label(key: str, dimension: str = "category") -> str:
    return CATEGORIES.get(key, key) if dimension == "category" else key


def top_safe_categories(overview: dict, n: int) -> list[str]:
    cats = [c for c in overview.get("top_categories", []) if c["key"] not in SENSITIVE_CATEGORIES
            and c["key"] != "other"]
    return [c.get("label") or _label(c["key"]) for c in cats[:n]]


def render_template(intent: str, data: dict) -> str:
    """`data` is the stats dict built by the orchestrator (plus `overview` where needed)."""
    if intent == "stats_count":
        if not data.get("count"):
            return "I can't find any of those in this export."
        return f"You watched {data['count']} of them, about {round(100 * data['share'])}% of everything."
    if intent == "stats_top":
        names = [str(i.get("label") or i["key"]) for i in data.get("items", [])][:3]
        if not names:
            return "I can't find anything to rank in this export."
        if len(names) == 1:
            return f"Top of the list: {names[0]}."
        if len(names) == 2:
            return f"Top of the list: {names[0]}, then {names[1]}."
        return f"Top of the list: {names[0]}, then {names[1]} and {names[2]}."
    if intent == "stats_time":
        peak = data.get("peak_hour")
        night = round(100 * data.get("night_share", 0.0))
        if peak is None:
            return f"{night}% of your watching happens late at night."
        return f"You watch most around {peak}:00, and {night}% of your watching happens late at night."
    if intent == "compare":
        if data.get("thin_data"):
            return "There isn't enough data in one of the periods to compare."
        up = data.get("increases") or []
        down = data.get("decreases") or []
        up_label = _label(up[0]["key"]) if up else None
        down_label = _label(down[0]["key"]) if down else None
        if up_label and down_label:
            return f"Lately {up_label} went up and {down_label} went down."
        if up_label:
            return f"Lately {up_label} went up."
        if down_label:
            return f"Lately {down_label} went down."
        return "Your mix hasn't changed much lately."
    if intent == "absence":
        names = [_label(k) for k in data.get("categories", [])][:3]
        if not names:
            return "There's hardly anything you skip; your taste is wide."
        return f"You almost never watch {_join(names)}."
    if intent == "summary":
        names = top_safe_categories(data.get("overview", data), 3)
        if not names:
            return "Your taste is spread out; I can't pick a clear favourite."
        return f"We mostly watch {_join(names)}."
    if intent == "opinion":
        per_day = data.get("per_active_day", data.get("overview", {}).get("per_active_day", 0))
        return f"I can't tell how you feel from titles alone, but you open about {per_day} videos a day."
    if intent == "search":
        if data.get("grounding") == "none" or not data.get("items"):
            names = top_safe_categories(data.get("overview", {}), 2)
            tail = (f"We mostly watch {_join(names)}; ask me about those." if names
                    else "Ask me about what we watched.")
            return f"That's not something your watch history tells me. {tail}"
        titles = [i["title"] for i in data["items"] if not i.get("suspicious")][:3]
        if not titles:
            return "I found a couple of oddly titled videos, but nothing I can describe."
        quoted = [f'"{t}"' for t in titles]
        return f"Here's what I found: {_join(quoted)}."
    raise ValueError(f"no template for intent {intent!r}")
