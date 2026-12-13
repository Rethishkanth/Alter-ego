import pytest

from app.services.chat.templates import render_template

OVERVIEW = {"top_categories": [{"key": "programming", "label": "programming and software", "share": 0.26},
                               {"key": "news_politics", "label": "news and politics", "share": 0.2},
                               {"key": "gaming", "label": "gaming", "share": 0.1},
                               {"key": "music", "label": "music", "share": 0.05}],
            "per_active_day": 2.1, "night_share": 0.32}

CASES = {
    "stats_count": ({"count": 39, "total": 151, "share": 0.2583},
                    "You watched 39 of them, about 26% of everything."),
    "stats_top": ({"items": [{"key": k, "events": n} for k, n in (("A", 9), ("B", 8), ("C", 7))]},
                  "Top of the list: A, then B and C."),
    "stats_time": ({"peak_hour": 7, "night_share": 0.3245},
                   "You watch most around 7:00, and 32% of your watching happens late at night."),
    "compare": ({"thin_data": False, "increases": [{"key": "gaming"}], "decreases": [{"key": "music"}]},
                "Lately gaming went up and music went down."),
    "absence": ({"categories": ["sports", "travel", "beauty_fashion"]},
                "You almost never watch sports, travel and beauty and fashion."),
    "summary": ({"overview": OVERVIEW}, "We mostly watch programming and software, gaming and music."),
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
