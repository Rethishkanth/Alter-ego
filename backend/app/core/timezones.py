"""Resolve a client-supplied IANA time zone name to one Postgres accepts.

Python's zoneinfo (tzdata) and Postgres (its own tz database, which may be older or newer)
disagree on renamed zones such as ``Asia/Calcutta`` -> ``Asia/Kolkata``. Names unknown to
Python are still rejected by the API; names Python knows but Postgres does not are mapped
through an explicit alias table and otherwise fall back to ``UTC``.
"""
from __future__ import annotations

import threading
from collections.abc import Collection
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import text
from sqlalchemy.orm import Session

FALLBACK = "UTC"

# Well-known renamed zones: legacy name -> current canonical name.
ALIASES: dict[str, str] = {
    "Asia/Calcutta": "Asia/Kolkata",
    "Asia/Saigon": "Asia/Ho_Chi_Minh",
    "Asia/Katmandu": "Asia/Kathmandu",
    "Asia/Rangoon": "Asia/Yangon",
    "Europe/Kiev": "Europe/Kyiv",
    "America/Buenos_Aires": "America/Argentina/Buenos_Aires",
    "America/Indianapolis": "America/Indiana/Indianapolis",
    "America/Louisville": "America/Kentucky/Louisville",
    "Atlantic/Faeroe": "Atlantic/Faroe",
    "Pacific/Truk": "Pacific/Chuuk",
    "Pacific/Ponape": "Pacific/Pohnpei",
}

_cache: frozenset[str] | None = None
_lock = threading.Lock()


def is_valid_zoneinfo(name: str) -> bool:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return False
    return True


def resolve_pg_timezone(name: str, pg_names: Collection[str]) -> str:
    """Pure resolver: return a name present in ``pg_names``, else an alias, else UTC."""
    if name in pg_names:
        return name
    alias = ALIASES.get(name)
    if alias and alias in pg_names:
        return alias
    return FALLBACK


def pg_timezone_names(db: Session) -> frozenset[str]:
    """Names Postgres accepts, loaded once per process."""
    global _cache
    if _cache is None:
        with _lock:
            if _cache is None:
                rows = db.execute(text("SELECT name FROM pg_timezone_names")).all()
                _cache = frozenset(r[0] for r in rows)
    return _cache


def resolve_timezone(db: Session, name: str | None) -> str:
    """Name safe to use in ``AT TIME ZONE`` on this database."""
    if not name:
        return FALLBACK
    return resolve_pg_timezone(name, pg_timezone_names(db))
