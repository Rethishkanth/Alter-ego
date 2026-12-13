import pytest

from app.core.config import Settings
from app.core.errors import InvalidAudio, TooLarge
from app.providers.stt import validate_audio

S = Settings(_env_file=None, APP_ENV="test")


def test_accepts_webm_ogg_mp4_wav_mp3_magic():
    assert validate_audio(b"\x1a\x45\xdf\xa3" + b"\x00" * 20, S) == "webm"
    assert validate_audio(b"OggS" + b"\x00" * 20, S) == "ogg"
    assert validate_audio(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 20, S) == "mp4"
    assert validate_audio(b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 20, S) == "wav"
    assert validate_audio(b"ID3\x04" + b"\x00" * 20, S) == "mp3"
    assert validate_audio(b"\xff\xfb\x90\x00" + b"\x00" * 20, S) == "mp3"


def test_rejects_unknown_magic():
    bad = (b"", b"hello world, not audio", b"\x89PNG\r\n\x1a\n" + b"\x00" * 20, b"RIFF\x00\x00\x00\x00AVI ")
    for blob in bad:
        with pytest.raises(InvalidAudio):
            validate_audio(blob, S)


def test_too_large():
    with pytest.raises(TooLarge):
        validate_audio(b"OggS" + b"\x00" * S.MAX_AUDIO_BYTES, S)
