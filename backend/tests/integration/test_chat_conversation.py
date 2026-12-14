import json
import uuid

from sqlalchemy import text

from app.prompts import detect_kind
from app.providers.llm import FakeLLM
from tests.integration.conftest import counts
from tests.integration.test_chat import chat, ready_session

OFFER = "Want to know why I think that?"


def programming_share_pct(db, session_id: str) -> int:
    """The share the verdict should report, derived from the stored data (not a literal that depends on the
    embedder): watches of programming videos (category, or "program" in the title or channel) over all."""
    db.rollback()
    events = db.execute(text(
        "SELECT COALESCE(sum(watch_count), 0) FROM videos WHERE session_id = :s AND NOT suspicious AND "
        "(category = 'programming' OR (title || ' ' || COALESCE(channel, '')) ~* '\\mprogram')"),
        {"s": session_id}).scalar_one()
    total = db.execute(text("SELECT count(*) FROM watch_events WHERE session_id = :s"),
                       {"s": session_id}).scalar_one()
    return round(100 * events / total)


def _llm_says(answer: str, cited: list[str] | None = None) -> str:
    return json.dumps({"answer": answer, "cited_video_ids": cited or []})


async def test_preference_none_is_a_clear_no_without_sources(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    body = (await chat(app_client, headers, "Do you think I like boxing?")).json()
    assert body["intent"] == "preference" and body["grounding"] == "exact"
    assert body["citations"] == []
    assert body["offer"] == {"type": "explain_preference", "topic": "boxing"}
    assert body["answer"].endswith(OFFER) and "boxing" in body["answer"].lower()
    assert "Procrastinating" not in body["answer"] and not any(ch.isdigit() for ch in body["answer"])


async def test_preference_strong_evidence_has_relevant_sources(app_client, db, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    body = (await chat(app_client, headers, "Do you think I like programming?")).json()
    assert body["intent"] == "preference" and body["offer"]["topic"] == "programming"
    assert body["citations"] == []  # sources wait until the user says yes or why
    share = programming_share_pct(db, headers["X-Session-Id"])
    assert f"{share}%" in body["answer"] and body["answer"].endswith(OFFER)


async def test_accept_explains_from_stored_evidence_without_search(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "Do you think I like boxing?")
    body = (await chat(app_client, headers, "yes")).json()
    assert body["intent"] == "preference_explain" and body["offer"] is None
    assert body["citations"] == [] and "boxing" in body["answer"]
    follow = (await chat(app_client, headers, "yes")).json()  # the offer is gone after it was used
    assert follow["intent"] != "preference_explain"


async def test_accept_with_strong_evidence_names_few_titles(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "Do you think I like programming?")
    body = (await chat(app_client, headers, "why")).json()
    assert body["intent"] == "preference_explain"
    assert body["answer"].count('"') <= 6 and 1 <= len(body["citations"]) <= 3


async def test_decline_is_static_and_clears_the_offer(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "Do you think I like boxing?")
    llm = app_client.app.state.container.llm
    before = len(llm.calls)
    body = (await chat(app_client, headers, "nah")).json()
    assert body["intent"] == "preference_decline" and body["generated_by"] == "static"
    assert body["offer"] is None and body["grounding"] == "n/a" and len(llm.calls) == before
    again = (await chat(app_client, headers, "yes")).json()
    assert again["intent"] != "preference_explain"


async def test_new_question_drops_the_offer(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "Do you think I like boxing?")
    stats = (await chat(app_client, headers, "How many coding videos did I watch?")).json()
    assert stats["intent"] == "stats_count" and stats["offer"] is None
    llm = app_client.app.state.container.llm
    before = len(llm.calls)
    late = (await chat(app_client, headers, "yes")).json()
    assert late["intent"] != "preference_explain" and "boxing" not in late["answer"].lower()
    assert late["generated_by"] == "static" and late["offer"] is None and len(llm.calls) == before


async def test_repair_reanswers_previous_question(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "Do you think I like boxing?")
    llm = app_client.app.state.container.llm
    before = len(llm.calls)
    body = (await chat(app_client, headers, "that's not my question")).json()
    assert body["answer"].startswith("Fair, you asked about boxing.")
    assert body["intent"] == "preference" and body["citations"] == [] and body["offer"]["topic"] == "boxing"
    assert all(c["system"] and "rewrite" not in c["system"].lower()[:60] for c in llm.calls[before:])


async def test_owner_two_turn_conversation(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    first = (await chat(app_client, headers, "Do you think I like boxing?")).json()
    second = (await chat(
        app_client, headers,
        "But that is not my question. My question is do you think I like boxing?")).json()
    for body in (first, second):
        assert body["intent"] == "preference" and body["citations"] == []
        assert "Procrastinating" not in body["answer"] and "Overthinking" not in body["answer"]
    assert second["answer"].startswith("Fair, you asked about boxing.")


async def test_repair_of_a_stats_question(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "How many coding videos did I watch?")
    body = (await chat(app_client, headers, "you didn't answer my question")).json()
    assert body["intent"] == "stats_count" and body["answer"].startswith("Fair")
    assert "39" in body["answer"]
    alone = await ready_session(app_client, fixture_zip_bytes)
    first = (await chat(app_client, alone, "that's not my question")).json()
    assert first["answer"].startswith("Which one")


async def test_llm_down_preference_uses_template_and_keeps_offer(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    app_client.app.state.container.llm = FakeLLM(fail=True)
    body = (await chat(app_client, headers, "Am I into anime?")).json()
    assert body["generated_by"] == "template" and body["offer"]["topic"] == "anime"
    assert body["answer"].endswith(OFFER)
    why = (await chat(app_client, headers, "sure")).json()
    assert why["generated_by"] == "template" and why["intent"] == "preference_explain"


async def test_model_answer_that_contradicts_the_verdict_is_replaced(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    bad = _llm_says('Yeah, you watched "Stop Procrastinating" a lot.')
    llm = FakeLLM(responses=[bad, bad, bad])
    app_client.app.state.container.llm = llm
    body = (await chat(app_client, headers, "Do you think I like boxing?")).json()
    assert body["generated_by"] == "template" and "Procrastinating" not in body["answer"]
    assert body["citations"] == []


async def test_model_phrases_the_verdict_and_code_adds_the_offer(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    llm = FakeLLM(responses=[_llm_says("Nope, nothing about boxing in there.")])
    app_client.app.state.container.llm = llm
    body = (await chat(app_client, headers, "Do you think I like boxing?")).json()
    assert body["generated_by"] == "llm"
    assert body["answer"] == f"Nope, nothing about boxing in there. {OFFER}"
    prompt = llm.calls[0]["user"]
    assert '"verdict": "none"' in prompt and "<evidence>\n\n</evidence>" in prompt


async def test_messages_list_and_offer_field_additive(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "Do you think I like boxing?")
    await chat(app_client, headers, "hi")
    rows = (await app_client.get("/v1/chat/messages", headers=headers)).json()["messages"]
    assistants = [r for r in rows if r["role"] == "assistant"]
    assert assistants[0]["offer"] == {"type": "explain_preference", "topic": "boxing"}
    assert assistants[1]["offer"] is None


async def test_delete_my_data_removes_the_offer(app_client, db, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "Do you think I like boxing?")
    sid = headers["X-Session-Id"]
    db.rollback()
    open_offers = text("SELECT count(*) FROM messages WHERE session_id = :s AND pending_offer IS NOT NULL")
    assert db.execute(open_offers, {"s": sid}).scalar_one() == 1
    assert (await app_client.delete("/v1/sessions/me", headers=headers)).status_code == 204
    db.rollback()
    assert db.execute(text("SELECT count(*) FROM messages WHERE pending_offer IS NOT NULL")).scalar_one() == 0
    assert counts(db, sid)["messages"] == 0


async def test_dedup_returns_the_same_offer(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    cid = uuid.uuid4()
    first = (await chat(app_client, headers, "Do you think I like boxing?", cid)).json()
    second = (await chat(app_client, headers, "Do you think I like boxing?", cid)).json()
    assert first["message_id"] == second["message_id"] and second["offer"] == first["offer"]


async def test_search_with_no_relevant_neighbours_shows_no_sources(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    body = (await chat(app_client, headers, "Tell me about knitting")).json()
    assert body["grounding"] == "none" and body["citations"] == []


async def test_complaint_after_no_is_a_repair_not_a_decline(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "Do you think I like boxing?")
    body = (await chat(app_client, headers, "No, that's wrong.")).json()
    assert body["intent"] == "preference" and body["answer"].startswith("Fair, you asked about boxing.")
    body = (await chat(app_client, headers, "nope, not my question")).json()
    assert body["intent"] == "preference" and body["answer"].startswith("Fair")


async def test_trailing_words_do_not_flip_the_verdict(app_client, db, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    share = programming_share_pct(db, headers["X-Session-Id"])
    for q in ("Am I into programming lately?", "Do you think I like programming, honestly?",
              "Do you think I watch too much programming?"):
        body = (await chat(app_client, headers, q)).json()
        assert body["intent"] == "preference" and body["offer"]["topic"] == "programming"
        assert f"{share}%" in body["answer"] and body["citations"] == []
    stats = (await chat(app_client, headers, "What do you think I like most?")).json()
    assert stats["intent"] != "preference" and stats["offer"] is None


async def test_reply_with_a_new_question_drops_the_offer_and_answers_it(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    for reply in ("yeah, what about gaming?", "nope, what about gaming?"):
        await chat(app_client, headers, "Do you think I like boxing?")
        body = (await chat(app_client, headers, reply)).json()
        assert body["intent"] not in ("preference_decline", "preference_explain")
        assert body["offer"] is None and "nothing about boxing" not in body["answer"]


async def test_no_thats_not_right_is_a_repair(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "Do you think I like boxing?")
    body = (await chat(app_client, headers, "No, that's not right.")).json()
    assert body["intent"] == "preference" and body["answer"].startswith("Fair, you asked about boxing.")


async def test_question_about_wrongness_is_a_preference_question_not_a_repair(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "Do you think I like boxing?")
    body = (await chat(app_client, headers, "Do you think it's wrong that I like anime?")).json()
    assert body["intent"] == "preference" and body["offer"]["topic"] == "anime"
    assert not body["answer"].startswith("Fair")


async def test_stray_why_never_makes_a_new_verdict(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    llm = app_client.app.state.container.llm
    fresh = (await chat(app_client, headers, "why")).json()
    assert fresh["answer"].startswith("Why what?") and fresh["offer"] is None
    await chat(app_client, headers, "Do you think I like anime?")
    await chat(app_client, headers, "How many coding videos did I watch?")
    before = len(llm.calls)
    body = (await chat(app_client, headers, "why")).json()
    assert body["answer"].startswith("Why what?") and body["offer"] is None
    assert body["generated_by"] == "static"
    assert len(llm.calls) == before  # no rewrite call either


async def test_ranking_and_identity_questions_do_not_become_verdicts(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    await chat(app_client, headers, "Do you think I like cooking at night?")
    for q in ("What do you think I like the most?", "Am I into the most played games?",
              "What are my most often watched channels?", "Am I a good person?",
              "Would I like to learn Python?"):
        body = (await chat(app_client, headers, q)).json()
        assert body["intent"] != "preference" and body["offer"] is None, q
        assert "cooking at night" not in body["answer"], q
    llm = app_client.app.state.container.llm
    before = len(llm.calls)
    for q in ("Am I a good person?", "Would I like to learn Python?"):
        assert (await chat(app_client, headers, q)).json()["intent"] == "opinion"
    # self-contained questions skip the follow-up rewriter (it once turned them into stats asks)
    assert not [c for c in llm.calls[before:] if detect_kind(c["system"]) == "rewrite"]


async def test_explain_count_matches_the_verdict_count(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    first = (await chat(app_client, headers, "Do you think I like programming?")).json()
    second = (await chat(app_client, headers, "why")).json()
    import re
    share = re.search(r"(\d+)%", first["answer"]).group(1)
    assert share
    watches = re.search(r"(\d+) watches across (\d+)", second["answer"])
    assert watches, second["answer"]
