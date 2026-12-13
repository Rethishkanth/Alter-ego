import json

from app.providers.llm import FakeLLM
from app.services.analysis.persona import PersonaCard, build_persona, persona_check, suggested_questions

OV = {"events": 151, "videos": 65, "channels": 62, "active_days": 72, "per_active_day": 2.1,
      "top_categories": [{"key": "programming", "label": "programming and software", "share": 0.26},
                         {"key": "music", "label": "music", "share": 0.1}],
      "top_channels": [{"name": "TechWorld with Nana", "events": 9}], "night_share": 0.32, "peak_hour": 7}
GOOD = {"voice": "Warm and witty.", "facts": ["a", "b", "c", "d", "e"], "catchphrase": "One more video"}


async def test_persona_valid_is_llm():
    card, src = await build_persona(FakeLLM(responses=[json.dumps(GOOD)]), OV, [], 2)
    assert src == "llm" and card["catchphrase"] == "One more video"


async def test_persona_invalid_three_times_is_template():
    bad = json.dumps({**GOOD, "facts": ["a"]})
    llm = FakeLLM(responses=[bad, bad, bad])
    card, src = await build_persona(llm, OV, [], 2)
    assert src == "template" and len(card["facts"]) == 5 and len(llm.calls) == 3


def test_persona_diagnosis_phrase_rejected():
    card = PersonaCard(**{**GOOD, "voice": "You are depressed."})
    assert persona_check(card)
    assert persona_check(PersonaCard(**GOOD)) == []


async def test_persona_examples_exclude_suspicious_and_sensitive(db_engine_or_none=None):
    # examples are built in SQL; verified in the integration suite via test_pipeline
    from app.services.analysis import persona
    assert persona.SENSITIVE_CATEGORIES >= {"news_politics", "self_help_mental_health"}


def test_suggested_questions_five():
    qs = suggested_questions(OV)
    assert len(qs) == 5 and "music" in qs[4]
