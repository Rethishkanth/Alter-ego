"""Pure upload reader: bytes in, list of raw history entries out. Raises AppErrors only."""
from __future__ import annotations

import io
import zipfile
import zlib
from typing import Any

import ijson

from app.core.config import Settings
from app.core.errors import InvalidUpload, TooLarge, UnsupportedFormat

_MIB = 1024 * 1024
_ZIP_MAGICS = (b"PK\x03\x04", b"PK\x05\x06")  # second one: empty archive
_BOM = b"\xef\xbb\xbf"


def _first_non_ws(data: bytes) -> int | None:
    if data.startswith(_BOM):
        data = data[len(_BOM):]
    stripped = data.lstrip()
    return stripped[0] if stripped else None


def _parse_json_array(raw: bytes) -> list[Any]:
    first = _first_non_ws(raw[:4096])
    if first != ord("["):
        raise UnsupportedFormat(detail="JSON top level is not an array")
    if raw.startswith(_BOM):
        raw = raw[len(_BOM):]
    try:
        return list(ijson.items(io.BytesIO(raw), "item"))
    except (ijson.JSONError, ValueError) as exc:
        raise InvalidUpload(detail="malformed JSON") from exc


def _select_member(infos: list[zipfile.ZipInfo]) -> zipfile.ZipInfo:
    files = [i for i in infos if not i.is_dir()]
    for info in files:
        if info.filename.lower().endswith("watch-history.json"):
            return info
    for info in files:
        name = info.filename.lower()
        if name.endswith(".json") and "history" in name:
            return info
    if any(i.filename.lower().endswith("watch-history.html") for i in files):
        raise UnsupportedFormat(detail="HTML_TAKEOUT")
    raise UnsupportedFormat(detail="no watch-history.json in zip")


def _read_zip(data: bytes, s: Settings) -> list[Any]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise InvalidUpload(detail="bad zip file") from exc
    with zf:
        infos = zf.infolist()
        if len(infos) > s.MAX_ZIP_MEMBERS:
            raise TooLarge(detail="too many zip members")
        if any(i.flag_bits & 0x1 for i in infos):
            raise InvalidUpload(detail="encrypted zip member")
        if sum(i.file_size for i in infos) > s.MAX_UNCOMPRESSED_MB * _MIB:
            raise TooLarge(detail="zip uncompressed size too large")
        for i in infos:
            if i.compress_size > 0 and i.file_size / i.compress_size > s.MAX_COMPRESSION_RATIO:
                raise TooLarge(detail="zip compression ratio too high")
        member = _select_member(infos)
        limit = s.MAX_JSON_MB * _MIB
        if member.file_size > limit:
            raise TooLarge(detail="history member too large")
        try:
            with zf.open(member) as fh:
                raw = fh.read(limit + 1)
        except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, EOFError) as exc:
            raise InvalidUpload(detail="unreadable zip member") from exc
        if len(raw) > limit:
            raise TooLarge(detail="history member exceeds limit while reading")
    return _parse_json_array(raw)


def read_history(data: bytes, filename: str | None, s: Settings) -> list[Any]:
    name = (filename or "").lower()
    if not name.endswith((".zip", ".json")):
        raise InvalidUpload(detail="bad or missing file extension")
    if len(data) > s.MAX_UPLOAD_MB * _MIB:
        raise TooLarge(detail="upload too large")
    if data.startswith(_ZIP_MAGICS):
        return _read_zip(data, s)
    first = _first_non_ws(data[:4096])
    if first == ord("["):
        return _parse_json_array(data)
    if first == ord("{"):
        raise UnsupportedFormat(detail="JSON top level is an object")
    raise InvalidUpload(detail="unrecognised file content")
