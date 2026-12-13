"""Slides, template lines and validated LLM captions. Numbers always come from code."""
from __future__ import annotations

import json
import logging
import re

from pydantic import BaseModel

from app.core.errors import LLMBadOutput, LLMUnavailable
from app.prompts.captions import CAPTIONS_SYSTEM, Captions, build_captions_user
from app.providers.llm import LLM
from app.providers.llm_json import generate_json
from app.taxonomy import CATEGORIES, SENSITIVE_CATEGORIES

logger = logging.getLogger("app.scorecard")

SLIDE_KEYS = ("intro", "top_categories", "night_owl", "binge", "streak", "loyalty_or_explorer",
              "mood_mix", "rewatch", "archetype")
TEMPLATE_HEADLINE = "Your year in videos"
HIDDEN_MOODS = frozenset({"anxious", "dark"})
MAX_WORDS = 14
BANNED = ("depress", "anxi", "therapy", "suicid", "politic", "religio", "sex", "weight", "diet",
          *(CATEGORIES[k].lower() for k in SENSITIVE_CATEGORIES))
# "10 pm" appears in the template line of the night slide.
ALWAYS_ALLOWED = (10.0,)
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _pct(share: float) -> int:
    return round(100 * share)


def _safe_categories(metrics: dict) -> list[dict]:
    return [c for c in metrics.get("top_categories", []) if not c.get("sensitive")]


def _safe_moods(metrics: dict) -> list[dict]:
    return [m for m in metrics.get("mood_mix", []) if m["key"] not in HIDDEN_MOODS]


def _loyalty_wins(metrics: dict, archetype: dict) -> bool:
    keys = {archetype.get("key"), (archetype.get("trait") or {}).get("key")}
    if "explorer" in keys and "loyalist" not in keys:
        return False
    if "loyalist" in keys and "explorer" not in keys:
        return True
    return metrics.get("loyalty", 0.0) / 0.50 >= metrics.get("diversity", 0.0) / 0.80


def build_slides(metrics: dict, archetype: dict) -> list[dict]:
    """The nine slides with data and a deterministic template line each."""
    events = metrics["events"]
    night_pct = _pct(metrics["night_share"])
    cats = [{"label": c["label"], "pct": _pct(c["share"])} for c in _safe_categories(metrics)[:3]]
    moods = [{"key": m["key"], "pct": _pct(m["share"])} for m in _safe_moods(metrics)[:3]]
    rewatched = metrics.get("most_rewatched")

    if cats:
        cat_line = f"Your top topic is {cats[0]['label']} at {cats[0]['pct']}% of watches."
    else:
        cat_line = "Your taste is too wide to pin to one topic."
    if _loyalty_wins(metrics, archetype):
        pct = _pct(metrics["loyalty"])
        loyal_data = {"variant": "loyalty", "loyalty_pct": pct}
        loyal_line = f"{pct}% of your watching comes from just five channels."
    else:
        loyal_data = {"variant": "explorer", "unique_channels": metrics["unique_channels"],
                      "diversity_pct": _pct(metrics["diversity"])}
        loyal_line = f"{metrics['unique_channels']} different channels. You like variety."
    mood_line = (f"Mostly {moods[0]['key']} vibes, at {moods[0]['pct']}% of watches." if moods
                 else "Your moods are all over the place.")
    if rewatched and rewatched["watch_count"] >= 2:
        rewatch_line = f"You came back to one video {rewatched['watch_count']} times."
    else:
        rewatch_line = "You rarely watch the same video twice."

    return [
        {"key": "intro", "data": {"events": events, "span_days": metrics["span_days"]},
         "line": f"{events} videos opened in {metrics['span_days']} days."},
        {"key": "top_categories", "data": {"categories": cats}, "line": cat_line},
        {"key": "night_owl", "data": {"night_pct": night_pct, "peak_hour": metrics["peak_hour"]},
         "line": f"{night_pct}% of your watching happens after 10 pm."},
        {"key": "binge", "data": {"longest_binge": metrics["longest_binge"],
                                  "binge_sessions": metrics["binge_sessions"]},
         "line": f"Your longest binge ran {metrics['longest_binge']} videos in a row."},
        {"key": "streak", "data": {"longest_streak_days": metrics["longest_streak_days"]},
         "line": f"Your longest streak: {metrics['longest_streak_days']} days in a row."},
        {"key": "loyalty_or_explorer", "data": loyal_data, "line": loyal_line},
        {"key": "mood_mix", "data": {"moods": moods}, "line": mood_line},
        {"key": "rewatch", "data": {"title": rewatched["title"] if rewatched else None,
                                    "watch_count": rewatched["watch_count"] if rewatched else 0},
         "line": rewatch_line},
        {"key": "archetype", "data": {"key": archetype["key"], "name": archetype["name"],
                                      "tagline": archetype["tagline"], "trait": archetype.get("trait")},
         "line": f"You are {archetype['name']}."},
    ]


def safe_metrics(metrics: dict, archetype: dict) -> dict:
    """Caption-safe copy: no titles, channel names, sensitive categories or anxious/dark moods."""
    rewatched = metrics.get("most_rewatched")
    return {
        "events": metrics["events"], "unique_videos": metrics["unique_videos"],
        "unique_channels": metrics["unique_channels"], "span_days": metrics["span_days"],
        "active_days": metrics["active_days"], "per_active_day": metrics["per_active_day"],
        "night_pct": _pct(metrics["night_share"]), "peak_hour": metrics["peak_hour"],
        "longest_binge": metrics["longest_binge"], "binge_sessions": metrics["binge_sessions"],
        "longest_streak_days": metrics["longest_streak_days"],
        "rewatch_pct": _pct(metrics["rewatch_ratio"]), "loyalty_pct": _pct(metrics["loyalty"]),
        "diversity_pct": _pct(metrics["diversity"]), "music_pct": _pct(metrics["music_share"]),
        "shorts_pct": _pct(metrics["shorts_share"]),
        "most_rewatched_times": rewatched["watch_count"] if rewatched else 0,
        "top_categories": [{"label": c["label"], "pct": _pct(c["share"])}
                           for c in _safe_categories(metrics)[:3]],
        "moods": [{"key": m["key"], "pct": _pct(m["share"])} for m in _safe_moods(metrics)[:3]],
        "archetype": archetype["name"],
        "trait": (archetype.get("trait") or {}).get("name"),
    }


def _collect_numbers(value, out: set[float]) -> None:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, (int, float)):
        out.add(float(value))
    elif isinstance(value, dict):
        for v in value.values():
            _collect_numbers(v, out)
    elif isinstance(value, list):
        for v in value:
            _collect_numbers(v, out)


def allowed_numbers(safe: dict) -> set[float]:
    base: set[float] = set()
    _collect_numbers(safe, base)
    out = set(base) | set(ALWAYS_ALLOWED)
    for v in base:
        if v == int(v):
            out.update((v - 1, v + 1))
    return out


def line_problems(text: str, allowed: set[float]) -> list[str]:
    problems: list[str] = []
    if len(text.split()) > MAX_WORDS:
        problems.append(f"over {MAX_WORDS} words")
    lowered = text.lower()
    if any(word in lowered for word in BANNED):
        problems.append("contains a banned word")
    if any(float(n) not in allowed for n in _NUMBER.findall(text)):
        problems.append("contains a number that is not in <metrics>")
    return problems


def caption_check(captions: BaseModel, allowed: set[float]) -> list[str]:
    """Problems that make the whole LLM output unusable (used as generate_json check)."""
    problems: list[str] = []
    lines: dict[str, str] = captions.lines  # type: ignore[attr-defined]
    missing = [k for k in SLIDE_KEYS if k not in lines]
    extra = [k for k in lines if k not in SLIDE_KEYS]
    if missing:
        problems.append(f"missing slide keys: {', '.join(missing)}")
    if extra:
        problems.append(f"unknown slide keys: {', '.join(extra)}")
    for label, text in [("headline", captions.headline), *lines.items()]:  # type: ignore[attr-defined]
        problems.extend(f"{label}: {p}" for p in line_problems(text, allowed))
    return problems


def headline_ok(headline: str, safe: dict) -> bool:
    return bool(headline.strip()) and not line_problems(headline, allowed_numbers(safe))


async def build_captions(llm: LLM, metrics: dict, archetype: dict, slides: list[dict],
                         retries: int) -> tuple[list[dict], str, str]:
    """Returns (slides with final lines, headline, captions_source 'llm' | 'template')."""
    safe = safe_metrics(metrics, archetype)
    allowed = allowed_numbers(safe)
    user = build_captions_user(json.dumps(safe), [(s["key"], s["line"]) for s in slides])
    seen: dict[str, Captions] = {}

    def check(obj: BaseModel) -> list[str]:
        seen["last"] = obj  # type: ignore[assignment]
        return caption_check(obj, allowed)

    candidate: Captions | None = None
    try:
        obj, _, _ = await generate_json(llm, system=CAPTIONS_SYSTEM, user=user, schema=Captions,
                                        retries=retries, max_tokens=450, temperature=0.9, check=check)
        candidate = obj  # type: ignore[assignment]
    except LLMBadOutput:
        candidate = seen.get("last")
        logger.warning("captions_bad_output salvage=%s", candidate is not None)
    except LLMUnavailable as exc:
        logger.warning("captions_fallback code=%s", exc.code)

    if candidate is None or set(candidate.lines) != set(SLIDE_KEYS):
        return slides, TEMPLATE_HEADLINE, "template"
    out: list[dict] = []
    used = 0
    for slide in slides:
        text = candidate.lines[slide["key"]].strip()
        if text and not line_problems(text, allowed):
            out.append({**slide, "line": text})
            used += 1
        else:
            out.append(slide)
    headline = candidate.headline.strip()
    if headline_ok(headline, safe):
        used += 1
    else:
        headline = TEMPLATE_HEADLINE
    return out, headline, "llm" if used else "template"
