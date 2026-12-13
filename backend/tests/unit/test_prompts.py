from app.prompts import PROMPT_VERSION, detect_kind
from app.prompts.persona import PERSONA_SYSTEM
from app.prompts.tagging import TAGGING_SYSTEM


def test_detect_kind_tagging_and_persona():
    assert detect_kind(TAGGING_SYSTEM) == "tagging"
    assert detect_kind(PERSONA_SYSTEM) == "persona"
    assert detect_kind("something else") == "unknown"
    assert PROMPT_VERSION == "2026-12-local-a"
