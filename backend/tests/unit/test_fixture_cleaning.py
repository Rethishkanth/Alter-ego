import json

from app.services.ingest.cleaning import clean_entries


def test_drop_counts_match_fixture(fixture_json_path):
    data = json.loads(fixture_json_path.read_text(encoding="utf-8"))
    r = clean_entries(data, 50000)
    assert r.entries_seen == 158
    assert len(r.events) == 151
    assert dict(r.dropped) == {"no_time": 1, "not_a_watch": 2, "ad": 1, "empty_title": 1, "duplicate": 2}
    assert r.removed_events == 1
    assert r.unique_videos == 65
    assert len({e.video_key for e in r.events if e.suspicious}) == 2
