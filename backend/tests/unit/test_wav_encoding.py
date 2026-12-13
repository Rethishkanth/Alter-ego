import io
import wave

import numpy as np

from app.providers.tts import encode_wav


def test_wav_header_and_rate():
    data = encode_wav(np.array([0.0, 0.5, -0.5, 2.0, -2.0], dtype=np.float32), 24000)
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    with wave.open(io.BytesIO(data)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()) == (24000, 1, 2, 5)
        pcm = np.frombuffer(w.readframes(5), dtype="<i2")
    assert pcm[3] == 32767 and pcm[4] == -32767  # clipped
