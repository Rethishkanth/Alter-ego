"""Prompt registry helpers."""
from __future__ import annotations

from typing import Literal

PROMPT_VERSION = "2026-12-local-a"

Kind = Literal["tagging", "persona", "rewrite", "chat", "captions", "unknown"]

_MARKERS: list[tuple[str, Kind]] = [
    ("classify youtube videos", "tagging"),
    ("you write the personality card", "persona"),
    ("rewrite the user's last message", "rewrite"),
    ("you are the user's ai twin", "chat"),
    ("you write short captions", "captions"),
]


def detect_kind(system: str) -> Kind:
    head = system.strip().lower()[:200]
    for marker, kind in _MARKERS:
        if head.startswith(marker):
            return kind
    return "unknown"
