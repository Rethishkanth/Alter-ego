import json
from pathlib import Path

from app.services.ingest.cleaning import clean_entries

REPO = Path(__file__).resolve().parents[3]
TAGS = REPO / "backend" / "evals" / "fixtures" / "test_tags.json"
FIXTURE = REPO / "test_data" / "watch-history.json"


def _events():
    entries = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return clean_entries(entries, 50000).events


def _tags():
    data = json.loads(TAGS.read_text(encoding="utf-8"))
    return {(i["title"][:500], i["channel"]): i for i in data["items"]}, data


def test_fixture_tags_cover_all_fixture_videos():
    tags, data = _tags()
    assert data["version"] == 1
    missing = {(e.title, e.channel) for e in _events() if not e.is_removed} - set(tags)
    assert not missing, missing


def test_fixture_programming_events_39():
    tags, _ = _tags()
    n = sum(1 for e in _events()
            if not e.is_removed and tags[(e.title, e.channel)]["category"] == "programming")
    assert n == 39
