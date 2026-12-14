import pytest

from app.services.chat.templates import render_template

OVERVIEW = {"top_categories": [{"key": "programming", "label": "programming and software", "share": 0.26},
                               {"key": "news_politics", "label": "news and politics", "share": 0.2},
                               {"key": "gaming", "label": "gaming", "share": 0.1},
                               {"key": "music", "label": "music", "share": 0.05}],
            "per_active_day": 2.1, "night_share": 0.32}

CASES = {
    "stats_count": ({"count": 39, "total": 151, "share": 0.2583},
                    "You watched 39 videos, about 26% of your 151 watches."),
    "stats_top": ({"items": [{"key": k, "events": n} for k, n in (("A", 9), ("B", 8), ("C", 7))]},
                  "Your top picks are A with 9 watches, B with 8 and C with 7."),
    "stats_time": ({"peak_hour": 7, "night_share": 0.3245},
                   "You watch most around 7 am, and 32% of your watching happens late at night."),
    "compare": ({"thin_data": False, "increases": [{"key": "gaming"}], "decreases": [{"key": "music"}]},
                "Lately gaming went up and music went down."),
    "absence": ({"categories": ["sports", "travel", "beauty_fashion"]},
                "You almost never watch sports, travel, and beauty and fashion."),
    "summary": ({"overview": OVERVIEW}, "We mostly watch programming and software, gaming, and music."),
    "opinion": ({"per_active_day": 2.1},
                "I can't tell how you feel from titles alone, but you open about 2.1 videos a day."),
    "search": ({"grounding": "strong", "items": [{"title": "T1"}, {"title": "T2"}, {"title": "T3"}]},
               'Here\'s what I found: "T1", "T2" and "T3".'),
}


@pytest.mark.parametrize("intent", list(CASES))
def test_every_template_renders(intent):
    data, expected = CASES[intent]
    assert render_template(intent, data) == expected


def test_zero_count_and_thin_data():
    zero = render_template("stats_count", {"count": 0, "share": 0})
    assert zero == "I can't find any of those in this export."
    assert render_template("compare", {"thin_data": True}) == \
        "There isn't enough data in one of the periods to compare."


def test_search_none_and_suspicious_only():
    out = render_template("search", {"grounding": "none", "items": [], "overview": OVERVIEW})
    assert out == ("That's not something your watch history tells me. We mostly watch programming and "
                   "software and gaming; ask me about those.")
    only_bad = {"grounding": "weak", "items": [{"title": "x", "suspicious": True}]}
    assert render_template("search", only_bad) == (
        "I found a couple of oddly titled videos, but nothing I can describe.")


def test_count_sentence_reads_naturally_with_filters():
    data = {"count": 32, "total": 151, "share": 0.2119, "filters": {"category": "programming and software"}}
    assert render_template("stats_count", data) == (
        "You watched 32 programming and software videos, about 21% of your 151 watches.")
    night = {"count": 49, "total": 151, "share": 0.3245, "filters": {"local_hours": "22:00-4:59"}}
    assert render_template("stats_count", night) == (
        "You watched 49 videos late at night, about 32% of your 151 watches.")
    one = {"count": 1, "total": 151, "share": 0.0066, "filters": {"channel": "Some Channel"}}
    assert render_template("stats_count", one) == (
        "You watched 1 video from Some Channel, about 1% of your 151 watches.")
    phrased = {"count": 5, "total": 10, "share": 0.5, "phrase": '5 videos about "rust"'}
    assert render_template("stats_count", phrased) == (
        'You watched 5 videos about "rust", about 50% of your 10 watches.')


def test_count_sentence_never_repeats_the_number():
    out = render_template("stats_count", {"count": 32, "total": 151, "share": 0.21,
                                          "filters": {"category": "gaming"}})
    assert out.count("32") == 1 and "of 32" not in out and "which is" not in out


def test_top_names_the_dimension_and_counts():
    data = {"dimension": "channel", "items": [{"key": "a", "label": "Alpha", "events": 9},
                                              {"key": "b", "label": "Beta", "events": 4}]}
    assert render_template("stats_top", data) == "Your top channels are Alpha with 9 watches and Beta with 4."
    one = {"dimension": "category", "items": [{"key": "gaming", "label": "gaming", "events": 3}]}
    assert render_template("stats_top", one) == "Your top topic is gaming, with 3 watches."


def test_time_uses_a_twelve_hour_clock():
    assert "around 12 am," in render_template("stats_time", {"peak_hour": 0, "night_share": 0.5})
    assert "around 12 pm," in render_template("stats_time", {"peak_hour": 12, "night_share": 0.5})
    assert "around 9 pm," in render_template("stats_time", {"peak_hour": 21, "night_share": 0.5})


def test_compare_includes_the_shares_when_known():
    data = {"thin_data": False,
            "increases": [{"key": "gaming", "a_share": 0.1, "b_share": 0.18}],
            "decreases": [{"key": "music", "a_share": 0.2, "b_share": 0.12}]}
    assert render_template("compare", data) == (
        "Lately gaming went up (from 10% to 18% of your watching) and music went down "
        "(from 20% to 12% of your watching).")
