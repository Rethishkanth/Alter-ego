from app.providers.tts import split_sentences


def test_split_sentences_max_400():
    text = ("This is a sentence. " * 60) + ("word " * 200)
    chunks = split_sentences(text)
    assert len(chunks) > 1
    assert all(0 < len(c) <= 400 for c in chunks)
    assert " ".join(chunks).split() == text.split()
    assert split_sentences("   ") == []
    assert split_sentences("One. Two!") == ["One. Two!"]
