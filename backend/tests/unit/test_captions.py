import json

from app.providers.llm import FakeLLM
from app.services.scorecard.archetypes import pick_archetype
from app.services.scorecard.captions import (
    SLIDE_KEYS,
    TEMPLATE_HEADLINE,
    allowed_numbers,
    build_captions,
    build_slides,
    safe_metrics,
)
from app.services.scorecard.metrics import compute_metrics
from tests.unit.test_metrics import T0, row

from datetime import timedelta  # isort: skip


def _setup():
    rows = [row(T0 + timedelta(hours=i * 7), pk=i % 4, category=["programming", "news_politics"][i % 2],
                mood="anxious" if i % 3 == 0 else "calm", channel=f"Chan{i % 3}", title=f"Title {i % 4}",
                wc=2) for i in range(12)]
    metrics = compute_metrics(rows, "UTC")
    archetype = pick_archetype(metrics)
    return metrics, archetype, build_slides(metrics, archetype)


def _llm_json(slides, **over):
    lines = {s["key"]: "Fresh playful line." for s in slides}
    lines.update(over.get("lines", {}))
    return json.dumps({"headline": over.get("headline", "Your wild year"), "lines": lines})


async def test_valid_llm_captions():
    metrics, archetype, slides = _setup()
    llm = FakeLLM(responses=[_llm_json(slides)])
    out, headline, source = await build_captions(llm, metrics, archetype, slides, 2)
    assert source == "llm" and headline == "Your wild year"
    assert [s["key"] for s in out] == list(SLIDE_KEYS)
    assert all(s["line"] == "Fresh playful line." for s in out)
    assert len(llm.calls) == 1


async def test_long_line_replaced_by_template():
    metrics, archetype, slides = _setup()
    long_line = " ".join(["word"] * 20)
    bad = _llm_json(slides, lines={"streak": long_line})
    llm = FakeLLM(responses=[bad, bad, bad])
    out, _, source = await build_captions(llm, metrics, archetype, slides, 2)
    streak = next(s for s in out if s["key"] == "streak")
    template = next(s for s in slides if s["key"] == "streak")
    assert streak["line"] == template["line"] and long_line not in [s["line"] for s in out]
    assert source == "llm" and len(llm.calls) == 3


async def test_unknown_number_rejected():
    metrics, archetype, slides = _setup()
    bad = _llm_json(slides, lines={"intro": "You watched 987654 videos."})
    llm = FakeLLM(responses=[bad, bad, bad])
    out, _, _ = await build_captions(llm, metrics, archetype, slides, 2)
    assert "987654" not in " ".join(s["line"] for s in out)
    assert "987654" not in json.dumps(allowed_numbers(safe_metrics(metrics, archetype)), default=list)


async def test_sensitive_word_rejected():
    metrics, archetype, slides = _setup()
    bad = _llm_json(slides, lines={"mood_mix": "Your anxious streak is showing."})
    llm = FakeLLM(responses=[bad, bad, bad])
    out, _, _ = await build_captions(llm, metrics, archetype, slides, 2)
    assert all("anxi" not in s["line"].lower() for s in out)
    bad_headline = _llm_json(slides, headline="Politics all year")
    out, headline, _ = await build_captions(FakeLLM(responses=[bad_headline] * 3), metrics, archetype,
                                            slides, 2)
    assert headline == TEMPLATE_HEADLINE


async def test_llm_down_all_template():
    metrics, archetype, slides = _setup()
    out, headline, source = await build_captions(FakeLLM(fail=True), metrics, archetype, slides, 2)
    assert source == "template" and headline == TEMPLATE_HEADLINE and out == slides


async def test_missing_keys_all_template():
    metrics, archetype, slides = _setup()
    bad = json.dumps({"headline": "Hi there", "lines": {"intro": "One line."}})
    out, _, source = await build_captions(FakeLLM(responses=[bad] * 3), metrics, archetype, slides, 2)
    assert source == "template" and out == slides


def test_prompt_metrics_are_caption_safe():
    metrics, archetype, _ = _setup()
    blob = json.dumps(safe_metrics(metrics, archetype)).lower()
    for banned in ("title ", "chan0", "news and politics", "anxious", "dark"):
        assert banned not in blob


def test_template_lines_pass_their_own_check():
    metrics, archetype, slides = _setup()
    from app.services.scorecard.captions import line_problems
    allowed = allowed_numbers(safe_metrics(metrics, archetype))
    assert all(not line_problems(s["line"], allowed) for s in slides)
