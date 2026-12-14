"""Phrasings found by the re-check: each parametrized test asserts on the message it was given."""

import pytest

from app.services.chat import preference as pref
from app.services.chat.dialogue import classify_reply, detect_repair, is_bare_reply, is_bare_why
from app.services.chat.output_guard import check_answer
from app.services.chat.router import PREFERENCE, route
from app.services.chat.slots import extract_preference_topic

STATS_ASKS = [
    "What do you think I like the most?",
    "What do you think I like most?",
    "What do you think I like most often?",
    "Am I into the most played games?",
    "Do you think I like the most popular channels?",
    "What are my most often watched channels?",
    "What is my favourite channel?",
    "Do you think my top channel is the best one?",
    "What do I like the least?",
]


@pytest.mark.parametrize("message", STATS_ASKS)
def test_ranking_phrases_are_stats_questions_anywhere_in_the_message(message):
    assert extract_preference_topic(message) is None
    assert route(message) != PREFERENCE
    assert route(message) in ("stats_top", "stats_count", "summary", "search")


@pytest.mark.parametrize(
    "message",
    [
        "Am I a good person?",
        "Am I a bad person for watching so much?",
        "Am I a boring person?",
        "Am I a nice person?",
        "Would I like to learn Python?",
        "Should I watch less?",
        "Would I like to become a developer?",
    ],
)
def test_identity_questions_are_not_taste_verdicts(message):
    assert extract_preference_topic(message) is None
    assert route(message) == "opinion"


@pytest.mark.parametrize(
    "message",
    [
        "Am I into the?",
        "Do you think I like the?",
        "Do you think I like my?",
        "Is it wrong that I watch so much?",
        "Do you think I like a lot?",
    ],
)
def test_determiners_and_fillers_are_never_a_topic(message):
    assert extract_preference_topic(message) is None
    assert route(message) != PREFERENCE


@pytest.mark.parametrize(
    "message, topic",
    [
        ("Do you think it's wrong that I like anime?", "anime"),
        ("Is it weird that I like cooking?", "cooking"),
        ("Do you think I like the anime?", "anime"),
        ("Do you think I like my cooking?", "cooking"),
        ("Am I into the boxing?", "boxing"),
    ],
)
def test_questions_about_the_user_stay_preference_questions(message, topic):
    assert extract_preference_topic(message) == topic
    assert route(message) == PREFERENCE
    assert detect_repair(message) is None


@pytest.mark.parametrize(
    "message",
    [
        "yeah, what about gaming?",
        "nope, what about gaming?",
        "No, that's not right.",
        "no, how many cooking videos?",
        "sure, do you think I like anime",
        "yes?? why",
        "no I asked about boxing",
    ],
)
def test_replies_with_a_second_clause_are_not_accept_or_decline(message):
    assert classify_reply(message) == "other"


@pytest.mark.parametrize(
    "message, kind",
    [
        ("yes", "accept"),
        ("Yeah", "accept"),
        ("sure thing", "accept"),
        ("ok", "accept"),
        ("go on", "accept"),
        ("Why?", "accept"),
        ("yes please", "accept"),
        ("no", "decline"),
        ("Nope.", "decline"),
        ("nah", "decline"),
        ("not now", "decline"),
        ("no thanks", "decline"),
    ],
)
def test_bare_replies_still_work(message, kind):
    assert classify_reply(message) == kind


@pytest.mark.parametrize(
    "message",
    [
        "No, that's not right.",
        "No, that's wrong.",
        "that's not right",
        "That's incorrect",
        "nope, not my question",
        "you didn't answer",
        "That's not what I asked.",
        "wrong answer",
        "No. You're wrong.",
    ],
)
def test_complaints_are_repairs(message):
    assert detect_repair(message) is not None


@pytest.mark.parametrize(
    "message",
    [
        "Is it wrong that I watch gaming?",
        "Why is that wrong?",
        "Do you think it's not right to like anime?",
        "What's wrong with my taste in music?",
    ],
)
def test_questions_about_wrongness_are_not_repairs(message):
    assert detect_repair(message) is None


@pytest.mark.parametrize("message", ["why", "Why?", "how come", "tell me why", "but why?"])
def test_bare_why(message):
    assert is_bare_why(message) and is_bare_reply(message)


@pytest.mark.parametrize("message", ["why do I watch so much coding", "yes I watch cooking, how many?"])
def test_real_questions_are_not_bare_replies(message):
    assert not is_bare_why(message) and not is_bare_reply(message)


# ----- output guard: topic, time qualifiers, units -----

EV = {
    "topic": "programming",
    "verdict": "a_lot",
    "count": 32,
    "videos": 10,
    "total": 151,
    "share_pct": 21,
    "top_channels": [],
    "titles": [{"title": "Docker Explained in 10 Minutes"}],
    "instead": ["music"],
}
STATS = pref.verdict_stats(EV)


def _g(answer, stats=STATS, intent="preference"):
    return check_answer(answer, intent=intent, stats=stats, evidence_ids=set())


def test_answer_must_name_the_current_topic():
    assert _g("Yeah, programming is a big part of it.") == []
    assert _g("Yeah, coding is all over your history.") == []  # category alias of the topic
    assert _g("Nope, it doesn't look like you're into cooking at night.")  # a different topic
    assert _g("Yeah, definitely.")  # no topic at all
    assert pref.verdict_stats({**EV, "topic": "boxing", "verdict": "none"})["topic"] == "boxing"
    none = pref.verdict_stats({**EV, "topic": "boxing", "verdict": "none"})
    assert _g("Nope, no boxing in your history.", none) == []
    assert _g("Nope, you're not into anime.", none)


@pytest.mark.parametrize(
    "phrase",
    ["lately", "recently", "these days", "nowadays", "at night", "right now", "this month", "currently"],
)
def test_time_qualifiers_are_not_repeated_as_facts(phrase):
    problems = _g(f"Yeah, programming is a big part of what you watch {phrase}.")
    assert problems and all("unit" not in p for p in problems)  # a qualifier, not a unit


def test_phrases_with_day_are_not_units_but_durations_are():
    assert _g("Yeah, programming is on your list every day.") == []
    assert _g("Yeah, programming took up 32 hours.")
    assert _g("Yeah, programming is hours of it.")
    assert _g("Yeah, programming is about 3 days of it.")


# ----- explain turn uses the verdict's unit -----


def test_explain_text_uses_the_same_count_as_the_verdict():
    text = pref.explain_text(EV | {"titles": [{"title": "A"}, {"title": "B"}]})
    assert "32 watches" in text and "10 programming videos" in text
    assert _g(text, {**pref.explain_stats(EV), "_titles": ["A", "B"]}, intent="preference_explain") == []
    one = pref.explain_text(EV | {"count": 1, "videos": 1, "titles": []})
    assert one.startswith("That's 1 watch across 1 programming video")
