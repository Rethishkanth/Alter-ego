"""Archetype rules: each rule returns a strength (value / threshold); >= 1 qualifies."""
from __future__ import annotations

SELF_IMPROVER_CATEGORIES = ("programming", "science_education", "self_help_mental_health",
                            "fitness_health", "finance_business")

ARCHETYPES: dict[str, dict[str, str]] = {
    "night_owl": {"name": "The Night Owl",
                  "tagline": "Your best ideas arrive after midnight. So do your videos."},
    "binge_diver": {"name": "The Binge Diver",
                    "tagline": "One video is a warm-up. The rabbit hole is the main event."},
    "loyalist": {"name": "The Loyalist",
                 "tagline": "You found your favourite creators and you never looked back."},
    "explorer": {"name": "The Explorer",
                 "tagline": "Every creator is a new door, and you open them all."},
    "self_improver": {"name": "The Self-Improver",
                      "tagline": "Your watch list doubles as a personal curriculum."},
    "soundtracker": {"name": "The Soundtrack Liver",
                     "tagline": "Life has a soundtrack and you keep it playing."},
    "newshound": {"name": "The Newshound",
                  "tagline": "You like to know what is going on, right now."},
    "comfort_rewatcher": {"name": "The Comfort Rewatcher",
                          "tagline": "Why look for something new when the favourites still work?"},
    "scroller": {"name": "The Shorts Scroller",
                 "tagline": "Quick hits, fast thumbs, no time to waste."},
}
BALANCED = {"key": "balanced_browser", "name": "The Balanced Browser",
            "tagline": "A bit of everything, and nothing too much."}

_ORDER = list(ARCHETYPES)


def _ratio(value: float, threshold: float) -> float:
    return value / threshold if threshold else 0.0


def _mix(metrics: dict, field: str) -> dict[str, float]:
    return {item["key"]: float(item["share"]) for item in metrics.get(field, [])}


def strengths(metrics: dict) -> dict[str, float]:
    cats = _mix(metrics, "category_mix")
    moods = _mix(metrics, "mood_mix")
    active_days = metrics.get("active_days", 0) or 0
    unique_videos = metrics.get("unique_videos", 0) or 0
    binge_rate = (metrics.get("binge_sessions", 0) / active_days) if active_days else 0.0
    channel_ratio = (metrics.get("unique_channels", 0) / unique_videos) if unique_videos else 0.0
    improver = sum(cats.get(k, 0.0) for k in SELF_IMPROVER_CATEGORIES)
    return {
        "night_owl": _ratio(metrics.get("night_share", 0.0), 0.30),
        "binge_diver": max(_ratio(metrics.get("longest_binge", 0), 15), _ratio(binge_rate, 0.5)),
        "loyalist": _ratio(metrics.get("loyalty", 0.0), 0.50),
        "explorer": min(_ratio(metrics.get("diversity", 0.0), 0.80), _ratio(channel_ratio, 0.60)),
        "self_improver": _ratio(improver, 0.45),
        "soundtracker": _ratio(metrics.get("music_share", 0.0), 0.35),
        "newshound": max(_ratio(cats.get("news_politics", 0.0), 0.20),
                         _ratio(moods.get("outrage", 0.0), 0.15)),
        "comfort_rewatcher": _ratio(metrics.get("rewatch_ratio", 0.0), 0.25),
        "scroller": _ratio(metrics.get("shorts_share", 0.0), 0.40),
    }


def pick_archetype(metrics: dict) -> dict:
    """Primary = highest qualifying strength, trait = second highest qualifying, else balanced_browser."""
    scores = strengths(metrics)
    qualifying = sorted((k for k, v in scores.items() if v >= 1.0),
                        key=lambda k: (-scores[k], _ORDER.index(k)))
    if not qualifying:
        return {**BALANCED, "trait": None}
    primary = qualifying[0]
    trait = None
    if len(qualifying) > 1:
        trait = {"key": qualifying[1], "name": ARCHETYPES[qualifying[1]]["name"]}
    return {"key": primary, **ARCHETYPES[primary], "trait": trait}
