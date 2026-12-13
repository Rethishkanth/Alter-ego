from app.core.config import Settings
from app.services.chat.retrieval import apply_thresholds, expand_topic

S = Settings(_env_file=None)


def cand(score, channel="a"):
    return {"score": score, "channel": channel, "title": f"t{score}"}


def test_thresholds_none_below_top1():
    assert apply_thresholds([cand(0.39), cand(0.35)], S)["grounding"] == "none"
    assert apply_thresholds([], S) == {"items": [], "top1": None, "kept": 0, "grounding": "none"}
    assert apply_thresholds([cand(0.28)], S)["grounding"] == "none"
    out = apply_thresholds([cand(0.39)], S)
    assert out["top1"] == 0.39 and out["items"] == []


def test_relative_cutoff():
    out = apply_thresholds([cand(0.70, "a"), cand(0.60, "b"), cand(0.56, "c"), cand(0.54, "d")], S)
    assert [i["score"] for i in out["items"]] == [0.70, 0.60, 0.56]


def test_max_two_per_channel():
    out = apply_thresholds([cand(0.7, "A"), cand(0.69, "a"), cand(0.68, "A"), cand(0.67, "b")], S)
    assert [i["channel"] for i in out["items"]] == ["A", "a", "b"]


def test_final_k():
    out = apply_thresholds([cand(0.7 - i * 0.001, str(i)) for i in range(10)], S)
    assert len(out["items"]) == 5


def test_grounding_strong_weak():
    assert apply_thresholds([cand(0.62, "a"), cand(0.55, "b")], S)["grounding"] == "strong"
    assert apply_thresholds([cand(0.62, "a")], S)["grounding"] == "weak"
    assert apply_thresholds([cand(0.45, "a"), cand(0.44, "b")], S)["grounding"] == "weak"


def test_expand_topic_only_for_bare_topic_words():
    assert expand_topic("workout", "fitness_health") == "workout. Topic: fitness and health"
    assert expand_topic("cooking shows Italian pasta", "food_cooking") == "cooking shows Italian pasta"
    assert expand_topic("workout", None) == "workout"
