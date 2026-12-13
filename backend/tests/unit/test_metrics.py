from datetime import datetime, timedelta, timezone

from app.services.scorecard.metrics import EventRow, compute_metrics

T0 = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)


def row(at, pk=1, category="programming", mood="calm", channel="A", source="youtube", short=False,
        title="T", wc=1, suspicious=False):
    return EventRow(watched_at=at, video_pk=pk, category=category, mood=mood, channel=channel,
                    source=source, is_short=short, title=title, watch_count=wc, suspicious=suspicious)


def test_binge_gap_20_min_continues_21_breaks():
    ok = [row(T0 + timedelta(minutes=20 * i), pk=i) for i in range(4)]
    assert compute_metrics(ok, "UTC")["longest_binge"] == 4
    broken = [row(T0, pk=1), row(T0 + timedelta(minutes=20), pk=2), row(T0 + timedelta(minutes=41), pk=3)]
    assert compute_metrics(broken, "UTC")["longest_binge"] == 2


def test_binge_sessions_need_five_events():
    rows = [row(T0 + timedelta(minutes=5 * i), pk=i) for i in range(5)]
    rows += [row(T0 + timedelta(days=1, minutes=5 * i), pk=10 + i) for i in range(4)]
    m = compute_metrics(rows, "UTC")
    assert m["binge_sessions"] == 1 and m["longest_binge"] == 5


def test_streak_across_local_midnight():
    rows = [row(datetime(2026, 3, 1, 10, 0, tzinfo=timezone.utc), pk=1),
            row(datetime(2026, 3, 1, 16, 0, tzinfo=timezone.utc), pk=2),
            row(datetime(2026, 3, 2, 16, 0, tzinfo=timezone.utc), pk=3)]
    utc = compute_metrics(rows, "UTC")
    assert utc["longest_streak_days"] == 2 and utc["active_days"] == 2
    tokyo = compute_metrics(rows, "Asia/Tokyo")  # 19:00 Mar 1, 01:00 Mar 2, 01:00 Mar 3 local
    assert tokyo["longest_streak_days"] == 3 and tokyo["span_days"] == 3


def test_night_share_in_timezone():
    rows = [row(datetime(2026, 3, 1, 23, 0, tzinfo=timezone.utc), pk=1),
            row(datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc), pk=2)]
    assert compute_metrics(rows, "UTC")["night_share"] == 0.5
    # 12:00 UTC = 21:00 Tokyo (day), 23:00 UTC = 08:00 Tokyo (day)
    assert compute_metrics(rows, "Asia/Tokyo")["night_share"] == 0.0
    assert compute_metrics(rows, "Asia/Tokyo")["hour_histogram"][8] == 1


def test_rewatch_ratio():
    rows = [row(T0 + timedelta(hours=i), pk=pk) for i, pk in enumerate([1, 1, 2, 3])]
    m = compute_metrics(rows, "UTC")
    assert m["rewatch_ratio"] == 0.25 and m["unique_videos"] == 3
    removed = rows + [row(T0 + timedelta(hours=9), pk=None, category=None, mood=None, channel=None)]
    assert compute_metrics(removed, "UTC")["rewatch_ratio"] == 0.25


def test_diversity_bounds():
    one = [row(T0 + timedelta(hours=i), pk=i, category="music") for i in range(5)]
    assert compute_metrics(one, "UTC")["diversity"] == 0.0
    cats = ["music", "gaming", "programming", "science_education", "news_politics", "comedy_entertainment",
            "sports", "fitness_health", "food_cooking", "self_help_mental_health", "finance_business",
            "film_tv", "vlog_lifestyle", "travel", "beauty_fashion", "kids_animation",
            "asmr_ambient_sleep", "other"]
    even = [row(T0 + timedelta(hours=i), pk=i, category=c) for i, c in enumerate(cats)]
    assert compute_metrics(even, "UTC")["diversity"] == 1.0
    assert compute_metrics([], "UTC")["diversity"] == 0.0


def test_loyalty_top5():
    rows = [row(T0 + timedelta(hours=i), pk=i, channel=f"C{i % 7}") for i in range(14)]
    m = compute_metrics(rows, "UTC")
    assert m["loyalty"] == round(10 / 14, 4) and len(m["top_channels"]) == 5
    assert m["unique_channels"] == 7


def test_empty_rows_do_not_crash():
    m = compute_metrics([], "UTC")
    assert m["events"] == 0 and m["peak_hour"] is None and m["most_rewatched"] is None


def test_most_rewatched_skips_suspicious():
    rows = [row(T0, pk=1, title="Evil", wc=99, suspicious=True), row(T0 + timedelta(hours=1), pk=2,
                                                                      title="Good", wc=4)]
    assert compute_metrics(rows, "UTC")["most_rewatched"] == {"title": "Good", "watch_count": 4}
