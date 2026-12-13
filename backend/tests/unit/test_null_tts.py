import pytest

from app.core.errors import TTSUnavailable
from app.providers.tts import NullTTS


async def test_null_tts_raises():
    with pytest.raises(TTSUnavailable) as info:
        await NullTTS().synthesize("hello")
    assert info.value.code == "TTS_UNAVAILABLE" and info.value.http_status == 503
