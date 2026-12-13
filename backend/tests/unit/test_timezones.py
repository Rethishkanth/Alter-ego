import pytest

from app.core.timezones import ALIASES, is_valid_zoneinfo, resolve_pg_timezone

PG = {"UTC", "Asia/Kolkata", "Asia/Ho_Chi_Minh", "Asia/Kathmandu", "Asia/Yangon", "Europe/Kyiv",
      "America/Argentina/Buenos_Aires", "Europe/Berlin"}


def test_valid_name_unchanged():
    assert resolve_pg_timezone("Europe/Berlin", PG) == "Europe/Berlin"


@pytest.mark.parametrize("old,new", [
    ("Asia/Calcutta", "Asia/Kolkata"), ("Asia/Saigon", "Asia/Ho_Chi_Minh"),
    ("Asia/Katmandu", "Asia/Kathmandu"), ("Asia/Rangoon", "Asia/Yangon"),
    ("Europe/Kiev", "Europe/Kyiv"), ("America/Buenos_Aires", "America/Argentina/Buenos_Aires"),
])
def test_aliases(old, new):
    assert ALIASES[old] == new
    assert resolve_pg_timezone(old, PG) == new


def test_alias_target_missing_falls_back_to_utc():
    assert resolve_pg_timezone("Asia/Calcutta", {"UTC"}) == "UTC"


def test_unknown_to_postgres_falls_back_to_utc():
    assert resolve_pg_timezone("Pacific/Kiritimati_Exotic", PG) == "UTC"


def test_zoneinfo_validation():
    assert is_valid_zoneinfo("Asia/Calcutta")
    assert not is_valid_zoneinfo("Mars/Olympus")
