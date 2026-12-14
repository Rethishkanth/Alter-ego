"""Deterministic answers built only from tool output (LLM down, guard failed, or nothing found)."""
from __future__ import annotations

from app.taxonomy import CATEGORIES, SENSITIVE_CATEGORIES


def _join(items: list[str]) -> str:
    """"a", "a and b", "a, b and c"; with an Oxford comma when an item already holds an "and"."""
    items = [i for i in items if i]
    if len(items) <= 1:
        return "".join(items)
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    comma = "," if any(" and " in i for i in items) else ""
    return ", ".join(items[:-1]) + f"{comma} and " + items[-1]


def hour_label(hour: int) -> str:
    """24-hour number to a spoken 12-hour label: 0 -> "12 am", 19 -> "7 pm"."""
    hour = int(hour) % 24
    return f"{hour % 12 or 12} {'am' if hour < 12 else 'pm'}"


def count_phrase(count: int, filters: dict | None = None, topic: str | None = None) -> str:
    """What was counted, as a noun phrase: "39 programming and software videos late at night"."""
    f = filters or {}
    noun = "video" if count == 1 else "videos"
    head = noun
    if f.get("category"):
        head = f"{f['category']} {noun}"
    elif f.get("mood"):
        head = f"{f['mood']} {noun}"
    tail: list[str] = []
    if f.get("channel"):
        tail.append(f"from {f['channel']}")
    if f.get("local_hours"):
        tail.append("late at night" if f["local_hours"].startswith("22:") else f"between {f['local_hours']}")
    if f.get("weekdays"):
        tail.append("on weekends" if f["weekdays"] == "weekend" else "on weekdays")
    if f.get("from") and f.get("to"):
        tail.append(f"between {f['from']} and {f['to']}")
    elif f.get("from"):
        tail.append(f"since {f['from']}")
    elif f.get("to"):
        tail.append(f"before {f['to']}")
    if topic and not f:
        tail.append(f'about "{topic}"')
    return " ".join([str(count), head, *tail])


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
        what = data.get("phrase") or count_phrase(data["count"], data.get("filters"), data.get("topic"))
        pct = round(100 * data.get("share", 0))
        if data.get("total"):
            return f"You watched {what}, about {pct}% of your {data['total']} watches."
        return f"You watched {what}, about {pct}% of everything."
    if intent == "stats_top":
        items = data.get("items", [])[:3]
        if not items:
            return "I can't find anything to rank in this export."
        names = [str(i.get("label") or i["key"]) for i in items]
        noun = {"channel": "channel", "category": "topic", "mood": "mood", "video": "video"}.get(
            data.get("dimension"), "pick")
        if len(names) == 1:
            return f"Your top {noun} is {names[0]}, with {items[0]['events']} watches."
        ranked = [f"{names[0]} with {items[0]['events']} watches",
                  *(f"{n} with {i['events']}" for n, i in zip(names[1:], items[1:], strict=True))]
        return f"Your top {noun}s are {_join(ranked)}."
    if intent == "stats_time":
        peak = data.get("peak_hour")
        night = round(100 * data.get("night_share", 0.0))
        if peak is None:
            return f"{night}% of your watching happens late at night."
        return (f"You watch most around {hour_label(peak)}, and {night}% of your watching "
                "happens late at night.")
    if intent == "compare":
        if data.get("thin_data"):
            return "There isn't enough data in one of the periods to compare."
        up = data.get("increases") or []
        down = data.get("decreases") or []
        up_label = _label(up[0]["key"]) if up else None
        down_label = _label(down[0]["key"]) if down else None
        def move(label: str, row: dict, word: str) -> str:
            if "a_share" in row and "b_share" in row:
                return (f"{label} went {word} (from {round(100 * row['a_share'])}% to "
                        f"{round(100 * row['b_share'])}% of your watching)")
            return f"{label} went {word}"

        if up_label and down_label:
            return f"Lately {move(up_label, up[0], 'up')} and {move(down_label, down[0], 'down')}."
        if up_label:
            return f"Lately {move(up_label, up[0], 'up')}."
        if down_label:
            return f"Lately {move(down_label, down[0], 'down')}."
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
    if intent == "preference":
        from app.services.chat.preference import verdict_text
        return verdict_text(data)
    if intent == "preference_explain":
        from app.services.chat.preference import explain_text
        return explain_text(data)
    raise ValueError(f"no template for intent {intent!r}")
