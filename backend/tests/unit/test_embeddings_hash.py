import numpy as np

from app.providers.embeddings import HashEmbedder


def test_hash_embedder_deterministic():
    a = HashEmbedder().embed(["React in 100 Seconds", "hello"])
    b = HashEmbedder().embed(["React in 100 Seconds", "hello"])
    assert np.array_equal(a, b)


def test_hash_embedder_normalised_384():
    out = HashEmbedder().embed(["one two three", "तनाव कम करने के आसान तरीके 🧘", "x"])
    assert out.shape == (3, 384) and out.dtype == np.float32
    assert np.allclose(np.linalg.norm(out, axis=1), 1.0, atol=1e-5)
