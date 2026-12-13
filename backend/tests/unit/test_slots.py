from datetime import datetime, timezone

from app.services.chat.slots import extract_filters

ANCHOR = datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)


def f(text, channels=frozenset(), tz="UTC", anchor=ANCHOR):
    return extract_filters(text, channels_norm=set(channels), tz=tz, anchor=anchor)


def test_hours_night_wraps():
    assert f("How much do I watch at night?")["hours"] == (22, 4)
    assert f("late night videos")["hours"] == (22, 4)
    assert f("in the morning")["hours"] == (5, 11)
    assert f("every afternoon")["hours"] == (12, 16)
    assert f("on evenings")["hours"] == (17, 21)


def test_in_month_year_range():
    got = f("What did I watch in November 2026?")
    assert got["date_from"] == datetime(2026, 11, 1, tzinfo=timezone.utc)
    assert got["date_to"] == datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert f("in 2025")["date_to"] == datetime(2026, 1, 1, tzinfo=timezone.utc)
    # a month after the anchor month means the previous year
    assert f("in december", anchor=datetime(2026, 9, 5, tzinfo=timezone.utc))["date_from"].year == 2025
    assert "date_to" not in f("since october")
    assert f("since october")["date_from"] == datetime(2026, 10, 1, tzinfo=timezone.utc)


def test_relative_ranges():
    assert f("yesterday")["date_from"] == datetime(2026, 11, 30, tzinfo=timezone.utc)
    assert f("today")["date_to"] == datetime(2026, 12, 2, tzinfo=timezone.utc)
    assert f("last month")["date_from"] == datetime(2026, 11, 1, tzinfo=timezone.utc)
    assert f("this week")["date_from"] == datetime(2026, 11, 30, tzinfo=timezone.utc)
    assert f("last year")["date_from"] == datetime(2025, 1, 1, tzinfo=timezone.utc)


def test_weekend():
    assert f("what do I watch on weekends")["weekdays"] == [5, 6]
    assert f("on a weekday")["weekdays"] == [0, 1, 2, 3, 4]


def test_category_synonyms():
    assert f("How many coding videos?")["category"] == "programming"
    assert f("What games do I watch?")["category"] == "gaming"
    assert f("Do I watch workout videos?")["category"] == "fitness_health"
    assert f("do I watch cooking shows about Italian pasta?")["category"] == "food_cooking"
    assert "category" not in f("Do I watch pasta videos?")
    assert "category" not in f("What car do I drive?")
    assert f("tell me about the music")["category"] == "music"


def test_channel_exact_match():
    channels = {"fireship", "tech with tim"}
    assert f("How often do I watch Fireship?", channels)["channel"] == "fireship"
    assert f("do I watch tech with tim", channels)["channel"] == "tech with tim"
    assert "channel" not in f("fire ship is cool", channels)
    assert "channel" not in f("fireships are cool", channels)


def test_anchor_not_now():
    old = datetime(2020, 3, 15, 12, tzinfo=timezone.utc)
    assert f("today", anchor=old)["date_from"] == datetime(2020, 3, 15, tzinfo=timezone.utc)
    assert f("in march", anchor=old)["date_from"].year == 2020


def test_session_time_zone_is_used():
    got = f("today", tz="Asia/Kolkata")
    assert got["date_from"].utcoffset().total_seconds() == 19800
    assert got["date_from"].hour == 0
