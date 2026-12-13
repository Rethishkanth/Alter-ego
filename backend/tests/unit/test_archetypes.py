from app.services.scorecard.archetypes import pick_archetype, strengths

BASE = {"night_share": 0.0, "longest_binge": 3, "binge_sessions": 0, "active_days": 30, "loyalty": 0.1,
        "diversity": 0.3, "unique_channels": 10, "unique_videos": 100, "music_share": 0.0,
        "rewatch_ratio": 0.0, "shorts_share": 0.0, "category_mix": [], "mood_mix": []}


def metrics(**over):
    return {**BASE, **over}


def test_night_owl():
    assert pick_archetype(metrics(night_share=0.4))["key"] == "night_owl"


def test_binge_diver_by_length_or_rate():
    assert pick_archetype(metrics(longest_binge=16))["key"] == "binge_diver"
    assert pick_archetype(metrics(binge_sessions=15))["key"] == "binge_diver"


def test_loyalist():
    assert pick_archetype(metrics(loyalty=0.6))["key"] == "loyalist"


def test_explorer_needs_both_conditions():
    assert pick_archetype(metrics(diversity=0.9, unique_channels=90))["key"] == "explorer"
    assert pick_archetype(metrics(diversity=0.9, unique_channels=10))["key"] == "balanced_browser"


def test_self_improver():
    mix = [{"key": "programming", "share": 0.3}, {"key": "fitness_health", "share": 0.2}]
    assert pick_archetype(metrics(category_mix=mix))["key"] == "self_improver"


def test_soundtracker():
    assert pick_archetype(metrics(music_share=0.5))["key"] == "soundtracker"


def test_newshound_by_category_or_mood():
    news = metrics(category_mix=[{"key": "news_politics", "share": 0.3}])
    assert pick_archetype(news)["key"] == "newshound"
    assert pick_archetype(metrics(mood_mix=[{"key": "outrage", "share": 0.2}]))["key"] == "newshound"


def test_comfort_rewatcher():
    assert pick_archetype(metrics(rewatch_ratio=0.4))["key"] == "comfort_rewatcher"


def test_scroller():
    assert pick_archetype(metrics(shorts_share=0.5))["key"] == "scroller"


def test_default_balanced_browser():
    result = pick_archetype(metrics())
    assert result["key"] == "balanced_browser" and result["name"] == "The Balanced Browser"
    assert result["trait"] is None


def test_trait_is_second():
    result = pick_archetype(metrics(rewatch_ratio=0.6, night_share=0.35))
    assert result["key"] == "comfort_rewatcher" and result["trait"]["key"] == "night_owl"
    assert strengths(metrics(rewatch_ratio=0.6))["comfort_rewatcher"] > 1
