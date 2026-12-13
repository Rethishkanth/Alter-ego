from app.providers.tts import TTSCache


def test_lru_eviction():
    cache = TTSCache(2)
    cache.put("a", b"1")
    cache.put("b", b"2")
    assert cache.get("a") == b"1"  # a is now most recent
    cache.put("c", b"3")
    assert cache.get("b") is None and cache.get("a") == b"1" and cache.get("c") == b"3"
    assert len(cache) == 2


def test_cache_key_includes_voice_and_text():
    base = TTSCache.key("kokoro", "af_heart", 1.0, "hello")
    assert base == TTSCache.key("kokoro", "af_heart", 1.0, "hello")
    assert base != TTSCache.key("kokoro", "am_adam", 1.0, "hello")
    assert base != TTSCache.key("kokoro", "af_heart", 1.0, "hello!")
    assert base != TTSCache.key("piper", "af_heart", 1.0, "hello")
    assert base != TTSCache.key("kokoro", "af_heart", 1.2, "hello")
