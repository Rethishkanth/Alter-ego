import io
import json
import zipfile

import pytest

from app.core.config import Settings
from app.core.errors import InvalidUpload, TooLarge, UnsupportedFormat
from app.services.ingest.reader import read_history

S = Settings(_env_file=None)
ENTRIES = [{"title": "Watched X", "time": "2026-10-01T10:00:00Z"}]


def _zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in members.items():
            zf.writestr(name, content)
    return buf.getvalue()


def test_reader_picks_watch_history_member():
    data = _zip({"Takeout/other.json": b'[{"title": "no"}]',
                 "Takeout/YouTube/history/Watch-History.JSON": json.dumps(ENTRIES).encode()})
    assert read_history(data, "Takeout.zip", S) == ENTRIES


def test_reader_plain_json():
    assert read_history(json.dumps(ENTRIES).encode(), "watch-history.json", S) == ENTRIES


def test_html_only_zip_unsupported():
    data = _zip({"Takeout/YouTube/history/watch-history.html": b"<html></html>"})
    with pytest.raises(UnsupportedFormat) as exc:
        read_history(data, "Takeout.zip", S)
    assert exc.value.detail == "HTML_TAKEOUT"


def test_empty_zip_unsupported():
    with pytest.raises(UnsupportedFormat):
        read_history(_zip({}), "Takeout.zip", S)


def test_zip_bomb_ratio_too_large():
    data = _zip({"Takeout/history/watch-history.json": b"0" * (5 * 1024 * 1024)})
    with pytest.raises(TooLarge):
        read_history(data, "Takeout.zip", S)


def test_too_many_members():
    s = Settings(_env_file=None, MAX_ZIP_MEMBERS=3)
    data = _zip({f"f{i}.txt": b"x" for i in range(5)})
    with pytest.raises(TooLarge):
        read_history(data, "Takeout.zip", s)


def test_non_zip_bytes_with_zip_name_invalid():
    with pytest.raises(InvalidUpload):
        read_history(b"this is not a zip at all", "Takeout.zip", S)


def test_json_object_top_level_unsupported():
    with pytest.raises(UnsupportedFormat):
        read_history(b'{"a": 1}', "watch-history.json", S)


def test_bad_extension_invalid():
    with pytest.raises(InvalidUpload):
        read_history(json.dumps(ENTRIES).encode(), "history.txt", S)
    with pytest.raises(InvalidUpload):
        read_history(json.dumps(ENTRIES).encode(), None, S)


def test_upload_size_limit():
    s = Settings(_env_file=None, MAX_UPLOAD_MB=1)
    with pytest.raises(TooLarge):
        read_history(b"[" + b" " * (2 * 1024 * 1024) + b"]", "a.json", s)


def test_malformed_json_invalid():
    with pytest.raises(InvalidUpload):
        read_history(b'[{"a": ', "a.json", S)
