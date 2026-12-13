import io
import uuid
import wave

import numpy as np
from sqlalchemy import text

from app.core.config import Settings
from app.core.errors import NoSpeech
from app.providers.stt import DisabledSTT, FakeSTT
from app.providers.tts import FakeTTS, NullTTS, encode_wav
from tests.integration.conftest import new_session
from tests.integration.test_chat import chat, ready_session


def wav_bytes(seconds: float = 0.2) -> bytes:
    return encode_wav(np.zeros(int(24000 * seconds), dtype=np.float32), 24000)


async def post_audio(client, headers, data: bytes, name: str = "recording.wav"):
    files = {"audio": (name, data, "application/octet-stream")}
    return await client.post("/v1/stt", headers=headers, files=files)


def add_message(db, session_id: str, role: str, body: str = "hello there") -> str:
    mid = str(uuid.uuid4())
    db.execute(text("INSERT INTO messages (id, session_id, role, text) VALUES (:i, :s, :r, :t)"),
               {"i": mid, "s": session_id, "r": role, "t": body})
    db.commit()
    return mid


async def test_stt_fake_ok(app_client):
    headers = await new_session(app_client)
    resp = await post_audio(app_client, headers, wav_bytes())
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"text": "how many coding videos did I watch", "duration_s": 2.0, "language": "en"}


async def test_stt_invalid_magic_400(app_client):
    headers = await new_session(app_client)
    resp = await post_audio(app_client, headers, b"this is definitely not audio at all", "x.wav")
    assert resp.status_code == 400 and resp.json()["error"]["code"] == "INVALID_AUDIO"


async def test_stt_too_large_413(app_client):
    headers = await new_session(app_client)
    big = b"OggS" + b"\x00" * Settings(_env_file=None).MAX_AUDIO_BYTES
    resp = await post_audio(app_client, headers, big)
    assert resp.status_code == 413 and resp.json()["error"]["code"] == "TOO_LARGE"


async def test_stt_disabled_503(app_client):
    app_client.app.state.container.stt = DisabledSTT()
    headers = await new_session(app_client)
    resp = await post_audio(app_client, headers, wav_bytes())
    assert resp.status_code == 503 and resp.json()["error"]["code"] == "STT_UNAVAILABLE"


async def test_stt_no_speech_422(app_client):
    app_client.app.state.container.stt = FakeSTT(error=NoSpeech())
    headers = await new_session(app_client)
    resp = await post_audio(app_client, headers, wav_bytes())
    assert resp.status_code == 422 and resp.json()["error"]["code"] == "NO_SPEECH"


async def test_tts_fake_ok_wav(app_client, db):
    app_client.app.state.container.tts = FakeTTS()
    headers = await new_session(app_client)
    mid = add_message(db, headers["X-Session-Id"], "assistant")
    resp = await app_client.get(f"/v1/tts/{mid}", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "audio/wav" and resp.content.startswith(b"RIFF")
    with wave.open(io.BytesIO(resp.content)) as w:
        assert w.getframerate() == 24000
    again = await app_client.get(f"/v1/tts/{mid}", headers=headers)
    assert again.content == resp.content and app_client.app.state.container.tts.calls == 1  # cached


async def test_tts_user_message_404(app_client, db):
    app_client.app.state.container.tts = FakeTTS()
    headers = await new_session(app_client)
    mid = add_message(db, headers["X-Session-Id"], "user")
    resp = await app_client.get(f"/v1/tts/{mid}", headers=headers)
    assert resp.status_code == 404 and resp.json()["error"]["code"] == "NOT_FOUND"


async def test_tts_other_session_404(app_client, db):
    app_client.app.state.container.tts = FakeTTS()
    owner = await new_session(app_client)
    other = await new_session(app_client)
    mid = add_message(db, owner["X-Session-Id"], "assistant")
    resp = await app_client.get(f"/v1/tts/{mid}", headers=other)
    assert resp.status_code == 404


async def test_tts_null_503(app_client, db):
    app_client.app.state.container.tts = NullTTS()
    headers = await new_session(app_client)
    mid = add_message(db, headers["X-Session-Id"], "assistant")
    resp = await app_client.get(f"/v1/tts/{mid}", headers=headers)
    assert resp.status_code == 503 and resp.json()["error"]["code"] == "TTS_UNAVAILABLE"


async def test_config_route_fields(app_client):
    app_client.app.state.container.tts = FakeTTS("af_heart")
    resp = await app_client.get("/v1/config")
    assert resp.status_code == 200
    body = resp.json()
    assert body == {"max_upload_mb": 50, "max_audio_s": 30, "llm": {"model": "llama3.2:3b"},
                    "stt": {"engine": "fake", "available": True},
                    "tts": {"engine": "fake", "voice": "af_heart", "available": True}}
    app_client.app.state.container.tts = NullTTS()
    body = (await app_client.get("/v1/config")).json()
    assert body["tts"]["engine"] == "null" and body["tts"]["available"] is False


async def test_chat_tts_available_flag(app_client, fixture_zip_bytes):
    headers = await ready_session(app_client, fixture_zip_bytes)
    container = app_client.app.state.container
    container.tts = FakeTTS()
    resp = await chat(app_client, headers, "How many coding videos did I watch?")
    assert resp.status_code == 200 and resp.json()["tts_available"] is True
    container.tts = NullTTS()
    resp = await chat(app_client, headers, "How many coding videos did I watch?")
    assert resp.json()["tts_available"] is False
