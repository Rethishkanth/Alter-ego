"""Expected tool values, recomputed from the fixture with plain Python (no SQL)."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

from app.services.ingest.cleaning import clean_entries
from app.taxonomy import CATEGORIES

BACKEND = Path(__file__).resolve().parents[1]
FIXTURE = BACKEND.parent / "test_data" / "watch-history.json"
TAGS = BACKEND / "evals" / "fixtures" / "test_tags.json"


def load_tags(path: Path = TAGS) -> dict[tuple[str, str | None], dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {(item["title"][:500], item["channel"]): item for item in data["items"]}


def compute(tz: str = "UTC", fixture: Path = FIXTURE, tags_path: Path = TAGS) -> dict:
    zone = ZoneInfo(tz)
    tags = load_tags(tags_path)
    events = clean_entries(json.loads(fixture.read_text(encoding="utf-8")), 50000).events
    total = len(events)
    categories: Counter = Counter()
    channels: Counter = Counter()
    videos: Counter = Counter()
    hours: Counter = Counter()
    night = 0
    for e in events:
        local = e.watched_at.astimezone(zone)
        hours[local.hour] += 1
        night += local.hour >= 22 or local.hour < 5
        if e.channel:
            channels[e.channel.strip().casefold(), e.channel] += 1
        if e.is_removed:
            continue
        tag = tags.get((e.title, e.channel))
        if tag:
            categories[tag["category"]] += 1
        if not e.suspicious:
            videos[e.title] += 1
    peak_hour = sorted(hours.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    top_channels = sorted(((n, name) for (_, name), n in channels.items()), key=lambda t: (-t[0], t[1]))
    rewatch = sorted(videos.items(), key=lambda kv: (-kv[1], kv[0]))[0]
    absent = [k for k in CATEGORIES if k != "other" and categories.get(k, 0) / total < 0.01]
    return {
        "events": total,
        "category_counts": dict(categories),
        "programming_events": categories["programming"],
        "top_channel": top_channels[0][1],
        "top_channel_events": top_channels[0][0],
        "peak_hour": peak_hour,
        "night_share": round(night / total, 4),
        "absent_categories": absent,
        "most_rewatched": rewatch,
    }
