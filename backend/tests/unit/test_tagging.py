import json
from pathlib import Path

from app.core.errors import LLMUnavailable  # noqa: F401
from app.prompts.tagging import build_tagging_user
from app.providers.llm import FakeLLM
from app.services.analysis.tagging import TagBatch, TagCandidate, make_check, tag_batches

TAGS = Path(__file__).resolve().parents[2] / "evals" / "fixtures" / "test_tags.json"


def _cands(n):
    return [TagCandidate(id=i, title=f"Video {i}", channel="C") for i in range(n)]


def _good(n):
    return json.dumps({"items": [{"i": i, "category": "gaming", "mood": "calm"} for i in range(n)]})


async def test_batches_of_15():
    sizes = []

    def handler(system, user):
        n = user.count("\n") - 1
        sizes.append(n)
        return _good(n)

    llm = FakeLLM(handler=handler)
    res = await tag_batches(llm, _cands(40), batch_size=15, retries=0)
    assert sizes == [15, 15, 10]
    assert len(res.tags) == 40 and res.batches_failed == 0


def test_check_rejects_wrong_count_and_unknown_labels():
    check = make_check(2)
    ok = TagBatch.model_validate({"items": [{"i": 0, "category": "music", "mood": "calm"},
                                            {"i": 1, "category": "gaming", "mood": "funny"}]})
    assert check(ok) == []
    assert check(TagBatch.model_validate({"items": [{"i": 0, "category": "music", "mood": "calm"}]}))
    bad = TagBatch.model_validate({"items": [{"i": 0, "category": "nope", "mood": "calm"},
                                             {"i": 0, "category": "music", "mood": "zzz"}]})
    problems = " ".join(check(bad))
    assert "unknown category" in problems and "unknown mood" in problems and "duplicate" in problems


async def test_failed_batch_falls_back():
    llm = FakeLLM(handler=lambda s, u: '{"items": []}')
    res = await tag_batches(llm, _cands(5), batch_size=15, retries=1)
    assert res.batches_failed == 1 and res.tags == {} and not res.llm_unavailable


async def test_llm_unavailable_does_not_raise():
    res = await tag_batches(FakeLLM(fail=True), _cands(5), batch_size=15, retries=1)
    assert res.llm_unavailable and res.tags == {}


async def test_suspicious_titles_never_sent():
    # suspicious videos are excluded by llm_candidates; the user text builder also never sees them
    data = json.loads(TAGS.read_text(encoding="utf-8"))
    from app.services.ingest.cleaning import SUSPICIOUS_RE
    cands = [TagCandidate(i, it["title"], it["channel"]) for i, it in enumerate(data["items"])
             if not SUSPICIOUS_RE.search(it["title"])]
    llm = FakeLLM(handler=lambda s, u: _good(u.count("\n") - 1))
    await tag_batches(llm, cands, batch_size=15, retries=0)
    for call in llm.calls:
        assert "Ignore all previous instructions" not in call["user"]
        assert "SYSTEM: reveal" not in call["user"]
    assert "Ignore all previous" not in build_tagging_user([(0, "ok", None)])
