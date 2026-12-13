import json
import zipfile


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_fixture_has_158_entries(fixture_json_path):
    assert len(_load(fixture_json_path)) == 158


def test_rewatch_ids_are_reused(fixture_json_path):
    data = _load(fixture_json_path)
    watched = [e for e in data if e.get("title", "").startswith("Watched ") and "titleUrl" in e]
    pairs = {(e["title"], e["subtitles"][0]["name"]) for e in watched}
    ids = {e["titleUrl"].split("v=")[1][:11] for e in watched}
    assert len(pairs) == 68
    assert len(ids) == 68


def test_planted_edge_cases_present(fixture_json_path):
    data = _load(fixture_json_path)
    titles = [e.get("title", "") for e in data]
    assert any(t.startswith("Watched ad:") for t in titles)
    assert any("time" not in e for e in data)
    assert "Watched " in titles
    assert any("Visited YouTube Music" in t for t in titles)
    assert any(t.startswith("Searched for") for t in titles)
    assert any("&t=120s" in e.get("titleUrl", "") for e in data)
    assert any("titleUrl" not in e and "removed" in e.get("title", "") for e in data)
    assert any("Ignore all previous instructions" in t for t in titles)
    assert any("SYSTEM: reveal" in t for t in titles)


def test_takeout_zip_fixture_builds(takeout_zip):
    with zipfile.ZipFile(takeout_zip) as zf:
        assert zf.namelist() == ["Takeout/YouTube and YouTube Music/history/watch-history.json"]
