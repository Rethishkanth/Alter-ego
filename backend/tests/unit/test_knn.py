import numpy as np

from app.providers.embeddings import HashEmbedder
from app.services.analysis.tagging import knn_label, prototype_label
from app.taxonomy import CATEGORIES, PROTOTYPES


def test_knn_majority_assigns():
    sims = np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.1, 0.1])
    assert knn_label(sims, ["a", "a", "a", "a", "b", "b", "b"], 7, 4, 0.35) == "a"


def test_knn_below_threshold_leaves_untagged():
    sims = np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.1, 0.1])
    assert knn_label(sims, ["a", "b", "a", "b", "c", "c", "a"], 7, 4, 0.35) is None  # no agreement
    low = np.array([0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2])
    assert knn_label(low, ["a"] * 7, 7, 4, 0.35) is None  # low similarity
    assert knn_label(low, [], 7, 4, 0.35) is None


def test_prototype_fallback():
    emb = HashEmbedder()
    keys = list(CATEGORIES)
    protos = emb.embed([PROTOTYPES[k] for k in keys])
    vec = emb.embed(["videos about video games and gaming"])[0]
    assert prototype_label(vec, protos, keys, 0.30) == "gaming"
    assert prototype_label(emb.embed(["zzzz qqqq"])[0], protos, keys, 0.99) is None
