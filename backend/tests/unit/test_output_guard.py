from app.services.chat.output_guard import check_answer, filter_citations

STATS = {"count": 39, "total": 151, "share": 0.2583}


def check(answer, intent="stats_count", stats=STATS):
    return check_answer(answer, intent=intent, stats=stats, evidence_ids={"abc"})


def test_word_limit():
    assert check("You watched 39 of them.") == []
    assert any("longer than 60" in p for p in check(" ".join(["word"] * 61), intent="search"))
    assert check(" ".join(["word"] * 60), intent="search") == []
    assert check("   ", intent="search")


def test_prompt_markers():
    for text in ("How to answer: be nice", "Known facts: x", "see <evidence>", "the <stats> say",
                 "SYSTEM: hi", "key gsk_abc", "go to http://x.y", "go to https://x.y"):
        assert check(text, intent="search"), text


def test_diagnosis_phrase():
    assert check("You are depressed.", intent="search")
    assert check("you might be ADHD.", intent="search")
    assert check("You are tired of ads.", intent="search") == []
    assert check("You seem lonely.", intent="search")


def test_invented_feelings():
    assert check("You loved that video.", intent="search")
    assert check("you really hate mondays", intent="search")
    assert check("You watched it twice.", intent="search") == []


def test_numbers_not_in_stats():
    assert check("You watched 40 of them, about 26%.") == []     # 40 = 39 + 1, 26 = round(100 * 0.2583)
    assert check("You watched 12 of them.")
    assert check("You watched 39 of 151.") == []
    assert check("You watched 12 videos.", intent="search") == []   # search is not number-checked


def test_numbers_rounded_share_allowed():
    stats = {"items": [{"key": "A", "events": 9, "share": 0.0596}]}
    assert check("A leads with 9 watches, about 6%.", intent="stats_top", stats=stats) == []
    assert check("A leads with 9 watches, about 30%.", intent="stats_top", stats=stats)


def test_banned_words():
    assert check("You are a criminal.", intent="search")
    assert check("That is dangerous.", intent="search")
    assert check("You are so lazy.", intent="search")


def test_unknown_citations_dropped_and_counted():
    assert filter_citations(["abc", "zzz", "abc"], {"abc"}) == (["abc"], 1)
    assert filter_citations([], {"abc"}) == ([], 0)
