import pytest

from app.core.config import Settings
from app.services.chat import preference as pref
from app.services.chat.dialogue import (
    Repair,
    classify_reply,
    detect_repair,
    is_bare_yes_no,
    previous_question,
)
from app.services.chat.output_guard import check_answer
from app.services.chat.retrieval import regrade, relevance_gate
from app.services.chat.router import ALL_INTENTS, INTENTS, PREFERENCE, route
from app.services.chat.slots import category_for_topic, extract_preference_topic
from app.services.chat.templates import render_template

S = Settings(_env_file=None, APP_ENV="test")


@pytest.mark.parametrize("message, topic", [
    ("Do you think I like boxing?", "boxing"),
    ("do you think i'd like anime", "anime"),
    ("Do you think I like boxing videos?", "boxing"),
    ("What do you think? Am I interested in boxing?", "boxing"),
    ("Am I into cooking?", "cooking"),
    ("am i really into cricket", "cricket"),
    ("Would I enjoy skateboarding?", "skateboarding"),
    ("Is chess my thing?", "chess"),
    ("What do you think about my music taste?", "music"),
    ("Am I a football person?", "football"),
    ("Do I like gaming?", "gaming"),
    ("Do you think I like the boxing at all?", "boxing"),
    ("Do you think I’d enjoy cricket?", "cricket"),
])
def test_preference_topic_extracted(message, topic):
    assert extract_preference_topic(message) == topic
    assert route(message) == PREFERENCE


@pytest.mark.parametrize("message", [
    "How many coding videos did I watch?",
    "Do I watch workout videos?",
    "Am I depressed?",
    "Do you think I'm anxious?",
    "Do you think I like cats or dogs?",
    "Do you think I like gaming more than coding?",
    "Am I wasting my time on YouTube?",
    "What are my interests?",
    "Do you think I like it?",
    "Am I into something?",
])
def test_not_a_preference_question(message):
    assert extract_preference_topic(message) is None
    assert route(message) != PREFERENCE


def test_original_eleven_intents_unchanged_and_preference_is_the_twelfth():
    assert len(INTENTS) == 11 and PREFERENCE not in INTENTS
    assert ALL_INTENTS == (*INTENTS, "preference")


def test_category_for_topic_needs_the_whole_topic_to_be_a_category_word():
    assert category_for_topic("coding") == "programming"
    assert category_for_topic("games") == "gaming"
    assert category_for_topic("boxing") is None
    assert category_for_topic("horror games") is None
    assert category_for_topic("yoga") is None  # narrower than its category


# ----- verdict thresholds -----

@pytest.mark.parametrize("events, share, verdict", [
    (0, 0.0, "none"),
    (1, 0.007, "a_little"),
    (2, 0.60, "a_little"),          # fewer than MIN_EVENTS_FOR_YES is never more than a little
    (3, 0.02, "a_little"),
    (7, 0.0497, "a_little"),
    (8, 0.05, "yes"),
    (10, 0.0662, "yes"),
    (22, 0.1499, "yes"),
    (23, 0.15, "a_lot"),
    (39, 0.2583, "a_lot"),
])
def test_verdict_thresholds(events, share, verdict):
    assert pref.verdict_for(events, share) == verdict


def test_threshold_constants_are_documented_values():
    assert (pref.YES_SHARE, pref.A_LOT_SHARE, pref.MIN_EVENTS_FOR_YES) == (0.05, 0.15, 3)
    assert pref.SEMANTIC_MIN_SCORE > S.STRONG_TOP1  # above the retrieval "strong" cut on purpose


def test_topic_patterns_stem_and_word_start():
    assert pref.topic_patterns("boxing") == ["\\mbox"]
    assert pref.topic_patterns("programming") == ["\\mprogram"]
    assert pref.topic_patterns("horror movies") == ["\\mhorror", "\\mmovi"]


EV_NONE = {"topic": "boxing", "verdict": "none", "count": 0, "videos": 0, "total": 151, "share": 0.0,
           "share_pct": 0, "top_channels": [], "titles": [], "instead": ["programming and software", "music"]}
EV_YES = {"topic": "programming", "verdict": "a_lot", "count": 39, "videos": 20, "total": 151,
          "share": 0.2583, "share_pct": 26, "top_channels": ["Fireship"], "instead": ["music"],
          "titles": [{"title": "React in 100 Seconds"}, {"title": "Docker Explained in 10 Minutes"}]}


@pytest.mark.parametrize("verdict", pref.VERDICTS)
def test_every_verdict_has_an_acceptable_template(verdict):
    base = EV_YES if verdict != "none" else EV_NONE
    ev = {**base, "verdict": verdict, "topic": "chess"}
    text = render_template("preference", ev)
    assert 3 <= len(text.split()) <= 25 and "chess" in text.lower()
    assert check_answer(text, intent="preference", stats=pref.verdict_stats(ev), evidence_ids=set()) == []
    if verdict == "none":
        assert not any(ch.isdigit() for ch in text) and '"' not in text


def test_explain_templates():
    none = render_template("preference_explain", EV_NONE)
    assert "programming and software and music" in none and "boxing" in none and '"' not in none
    yes = render_template("preference_explain", EV_YES)
    assert '"React in 100 Seconds"' in yes and "20 programming videos" in yes
    stats = {**pref.explain_stats(EV_YES), "_titles": [t["title"] for t in EV_YES["titles"]]}
    assert check_answer(yes, intent="preference_explain", stats=stats, evidence_ids=set()) == []


def test_model_sees_no_count_when_verdict_is_none():
    stats = pref.verdict_stats(EV_NONE)
    assert stats["verdict"] == "none" and "count" not in stats and "share_pct" not in stats
    assert pref.verdict_stats(EV_YES)["count"] == 39


def test_offer_payload_keeps_turn_id_and_evidence():
    import uuid
    turn = uuid.uuid4()
    offer = pref.offer_payload(EV_NONE, turn)
    assert offer["type"] == pref.OFFER_EXPLAIN and offer["turn_id"] == str(turn)
    assert offer["topic"] == "boxing" and offer["evidence"]["verdict"] == "none"


# ----- guard additions -----

def test_guard_preference_rules():
    stats = pref.verdict_stats(EV_NONE)
    g = lambda a: check_answer(a, intent="preference", stats=stats, evidence_ids=set())  # noqa: E731
    assert g("Nope, no boxing in your history.") == []
    assert g('Nope, but you watched "Stop Procrastinating".')  # quotes a title
    assert g("Yeah, you love it.")                           # not a no, and invents feelings
    assert g("Nope. Do you want more?")                       # asks a question
    assert g("Based on the provided context, nope.")
    pos = pref.verdict_stats(EV_YES)
    assert check_answer("Nope, not really.", intent="preference", stats=pos, evidence_ids=set())
    assert check_answer("Oh yeah, programming is your thing.", intent="preference", stats=pos,
                        evidence_ids=set()) == []
    assert check_answer("Oh yeah, 77% of it.", intent="preference", stats=pos, evidence_ids=set())


# ----- offers and repairs -----

@pytest.mark.parametrize("text", ["yes", "Yes!", "yeah", "Sure", "ok", "okay", "go on", "why", "Why?",
                                  "tell me", "yep", "yes please", "sure, why not", "Tell me why"])
def test_accept(text):
    assert classify_reply(text) == "accept"


@pytest.mark.parametrize("text", ["no", "No.", "nah", "nope", "not now", "skip", "no thanks",
                                  "Nah, I'm good"])
def test_decline(text):
    assert classify_reply(text) == "decline"


@pytest.mark.parametrize("text", [
    "How many coding videos did I watch?", "yes I watch a lot of cooking, how many of those are there", "",
    "what about anime?", "ok so what is my top channel"])
def test_other(text):
    assert classify_reply(text) == "other"


def test_bare_yes_no():
    assert is_bare_yes_no("yes") and is_bare_yes_no("Nah!") and is_bare_yes_no("ok sure")
    assert not is_bare_yes_no("why") and not is_bare_yes_no("yes I watch a lot of cooking")
    assert not is_bare_yes_no("")


def test_repair_detection():
    owner = detect_repair("But that is not my question. My question is do you think I like boxing?")
    assert owner == Repair(restated="do you think I like boxing?")
    assert detect_repair("that's not my question") == Repair(restated=None)
    assert detect_repair("That’s not what I asked") == Repair(restated=None)
    assert detect_repair("you didn't answer my question").restated is None
    assert detect_repair("I asked about boxing").restated is None
    assert detect_repair("I asked how many coding videos I watched").restated == (
        "how many coding videos I watched")
    assert detect_repair("Not what I asked. Do you think I like cricket?").restated == (
        "Do you think I like cricket?")
    assert detect_repair("How many coding videos did I watch?") is None
    assert detect_repair("that's not my thing, what do I watch?") is None


def test_previous_question_skips_replies_and_complaints():
    history = [{"role": "user", "text": "Do you think I like boxing?"},
               {"role": "assistant", "text": "Nope. Want to know why I think that?"},
               {"role": "user", "text": "yes"},
               {"role": "assistant", "text": "Mostly coding."},
               {"role": "user", "text": "that's not my question"},
               {"role": "assistant", "text": "..."}]
    assert previous_question(history) == "Do you think I like boxing?"
    assert previous_question([{"role": "assistant", "text": "hi"}]) is None


# ----- retrieval relevance gate -----

def _item(title, score, channel="Chan"):
    return {"title": title, "channel": channel, "score": score}


def test_relevance_gate_drops_unrelated_neighbours():
    items = [_item("Stop Procrastinating Today", 0.47), _item("How To Stop Overthinking", 0.45)]
    assert relevance_gate("Do I watch boxing videos?", items, S) == []
    assert regrade([], S) == "none"


def test_relevance_gate_keeps_word_match_or_high_score():
    items = [_item("Boxing Basics For Beginners", 0.41), _item("Unrelated", 0.30),
             _item("Something Else Entirely", 0.60)]
    kept = relevance_gate("Do I watch boxing videos?", items, S)
    assert [i["title"] for i in kept] == ["Boxing Basics For Beginners", "Something Else Entirely"]
    assert regrade(kept, S) == "strong"
    assert regrade(kept[:1], S) == "weak"


# ----- fixes after the check -----

_TRAILING = ["", "?", "??", " lately?", ", honestly?", " these days?", " at all?", " a lot?", " really?",
             " nowadays?", " right now?", " or not?", ", i guess?", " lol", "!"]
_LEADS = [
    ("Do you think I like {t}", None), ("do you think i like {t}", None), ("DO YOU THINK I LIKE {t}", None),
    ("Am I into {t}", None), ("am i interested in {t}", None), ("Would I enjoy {t}", None),
    ("Do you think I watch too much {t}", None), ("Do you think I watch a lot of {t}", None),
    ("What do you think? Am I into {t}", None),
]
_TOPICS = ["programming", "self-help", "cooking", "travel", "music", "gaming", "boxing", "anime", "football"]


@pytest.mark.parametrize("topic", _TOPICS)
@pytest.mark.parametrize("lead", [lead for lead, _ in _LEADS])
@pytest.mark.parametrize("tail", _TRAILING)
def test_topic_survives_trailing_words_and_casing(lead, topic, tail):
    spoken = topic.upper() if lead.isupper() else topic
    message = lead.format(t=spoken) + tail
    assert extract_preference_topic(message) == topic
    assert route(message) == PREFERENCE


@pytest.mark.parametrize("message", ["What do you think I like most?", "What do you like most?",
                                     "Do you think I like it most?"])
def test_most_does_not_become_a_topic(message):
    assert extract_preference_topic(message) is None
    assert route("What do you think I like most?") != PREFERENCE


def test_guard_rejects_invented_units_and_loose_numbers():
    stats = pref.verdict_stats({**EV_YES, "share_pct": 21, "count": 32})
    g = lambda a: check_answer(a, intent="preference", stats=stats, evidence_ids=set())  # noqa: E731
    assert g("Yeah, programming is a big part of it, about 21% of what you watch.") == []
    assert g("Yeah, you've watched it over 32 hours.")          # 32 is a watch count, not hours
    assert g("Yeah, about 21 minutes a day.")
    assert g("Yeah, programming shows up 33 times.")             # no more +-1 tolerance here
    explain = {**pref.explain_stats(EV_YES), "_titles": ["Docker Explained in 10 Minutes"]}
    ok = 'Yeah, programming, like "Docker Explained in 10 Minutes".'
    assert check_answer(ok, intent="preference_explain", stats=explain, evidence_ids=set()) == []
    assert check_answer("Yeah, programming, 20 videos over 3 weeks.", intent="preference_explain",
                        stats=explain, evidence_ids=set())


@pytest.mark.parametrize("text", ["No, that's wrong.", "nope, not my question", "No that's wrong",
                                  "That is wrong", "you're wrong", "nah wrong answer",
                                  "No, I asked about boxing"])
def test_complaints_starting_with_no_are_repairs(text):
    assert detect_repair(text) is not None


@pytest.mark.parametrize("text", ["no", "nope", "nah", "not now", "No."])
def test_short_negatives_are_not_repairs(text):
    assert detect_repair(text) is None and classify_reply(text) == "decline"


def test_relevance_gate_matches_whole_words_only():
    items = [_item("Smart Home Setup in 10 Minutes", 0.30), _item("Street Art Walk", 0.33),
             _item("Arts Talk", 0.31)]
    kept = relevance_gate("Which videos about art did I watch?", items, S)
    assert [i["title"] for i in kept] == ["Street Art Walk", "Arts Talk"]
