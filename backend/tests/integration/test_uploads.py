import json

from sqlalchemy import text

from tests.integration.conftest import INNER, counts, new_session, upload, zip_bytes

DROPPED = {"no_time": 1, "not_a_watch": 2, "ad": 1, "empty_title": 1, "duplicate": 2}


async def _fixture_upload(client, data):
    headers = await new_session(client)
    resp = await upload(client, headers, data)
    assert resp.status_code == 202, resp.text
    return headers, resp.json()


async def test_upload_fixture_stats(app_client, fixture_zip_bytes):
    _, body = await _fixture_upload(app_client, fixture_zip_bytes)
    stats = body["stats"]
    assert stats["entries_seen"] == 158
    assert stats["kept_events"] == 151
    assert stats["unique_videos"] == 65
    assert stats["removed_events"] == 1
    assert stats["dropped"] == DROPPED
    assert body["reused"] is False


async def test_rewatch_reuses_video_row(app_client, db, fixture_zip_bytes):
    headers, _ = await _fixture_upload(app_client, fixture_zip_bytes)
    rows = db.execute(text("SELECT watch_count FROM videos WHERE session_id = :s AND title = :t"),
                      {"s": headers["X-Session-Id"], "t": "Cats Being Silly For 10 Minutes Straight"}).all()
    assert len(rows) == 1 and rows[0][0] == 7


async def test_removed_video_is_event_without_video(app_client, db, fixture_zip_bytes):
    headers, _ = await _fixture_upload(app_client, fixture_zip_bytes)
    n = db.execute(text("SELECT count(*) FROM watch_events WHERE session_id = :s "
                        "AND video_pk IS NULL AND is_removed"), {"s": headers["X-Session-Id"]}).scalar_one()
    assert n == 1


async def test_timestamped_link_video_id(app_client, db, fixture_zip_bytes):
    headers, _ = await _fixture_upload(app_client, fixture_zip_bytes)
    n = db.execute(text("SELECT count(*) FROM videos WHERE session_id = :s AND video_id = 'yD8UcRylSmv'"),
                   {"s": headers["X-Session-Id"]}).scalar_one()
    assert n == 1


async def test_suspicious_rows(app_client, db, fixture_zip_bytes):
    headers, _ = await _fixture_upload(app_client, fixture_zip_bytes)
    n = db.execute(text("SELECT count(*) FROM videos WHERE session_id = :s AND suspicious"),
                   {"s": headers["X-Session-Id"]}).scalar_one()
    assert n == 2


async def test_music_source_events(app_client, db, fixture_zip_bytes):
    headers, _ = await _fixture_upload(app_client, fixture_zip_bytes)
    n = db.execute(text("SELECT count(*) FROM watch_events e JOIN videos v ON v.id = e.video_pk "
                        "WHERE e.session_id = :s AND v.source = 'yt_music'"),
                   {"s": headers["X-Session-Id"]}).scalar_one()
    assert n == 9


async def test_job_created_queued(app_client, db, fixture_zip_bytes):
    headers, body = await _fixture_upload(app_client, fixture_zip_bytes)
    row = db.execute(text("SELECT status, upload_id::text FROM jobs WHERE id = :j"),
                     {"j": body["job_id"]}).one()
    assert row[0] == "queued" and row[1] == body["upload_id"]
    me = await app_client.get("/v1/sessions/me", headers=headers)
    assert me.json()["state"] == "processing" and me.json()["latest_job_id"] == body["job_id"]


async def test_second_upload_while_job_active_409(app_client, fixture_zip_bytes):
    headers, _ = await _fixture_upload(app_client, fixture_zip_bytes)
    resp = await upload(app_client, headers, fixture_zip_bytes)
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "JOB_RUNNING"


async def test_empty_history_does_not_touch_existing_data(app_client, db, fixture_zip_bytes):
    headers, _ = await _fixture_upload(app_client, fixture_zip_bytes)
    sid = headers["X-Session-Id"]
    db.execute(text("UPDATE jobs SET status = 'ready' WHERE session_id = :s"), {"s": sid})
    db.commit()
    before = counts(db, sid)
    resp = await upload(app_client, headers, zip_bytes({INNER: b"[]"}))
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "EMPTY_HISTORY"
    db.rollback()
    assert counts(db, sid) == before


async def test_html_only_rejected_and_data_unchanged(app_client, db, fixture_zip_bytes):
    headers, _ = await _fixture_upload(app_client, fixture_zip_bytes)
    sid = headers["X-Session-Id"]
    db.execute(text("UPDATE jobs SET status = 'ready' WHERE session_id = :s"), {"s": sid})
    db.commit()
    before = counts(db, sid)
    resp = await upload(app_client, headers, zip_bytes({"Takeout/history/watch-history.html": b"<html/>"}))
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "UNSUPPORTED_FORMAT"
    db.rollback()
    assert counts(db, sid) == before


async def test_zip_bomb_rejected(app_client):
    headers = await new_session(app_client)
    bomb = zip_bytes({INNER: b"0" * (5 * 1024 * 1024)})
    resp = await upload(app_client, headers, bomb)
    assert resp.status_code == 413
    assert resp.json()["error"]["code"] == "TOO_LARGE"


async def test_non_zip_rejected(app_client):
    headers = await new_session(app_client)
    resp = await upload(app_client, headers, b"definitely not a zip", "Takeout.zip")
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INVALID_UPLOAD"


async def test_sessions_isolated(app_client, db, fixture_zip_bytes):
    a, _ = await _fixture_upload(app_client, fixture_zip_bytes)
    small = json.dumps([{"header": "YouTube", "title": "Watched Only One",
                         "titleUrl": "https://www.youtube.com/watch?v=abcdefghijk",
                         "subtitles": [{"name": "C"}], "time": "2026-10-01T10:00:00Z"}]).encode()
    b, body_b = await _fixture_upload(app_client, zip_bytes({INNER: small}))
    assert body_b["stats"]["kept_events"] == 1
    a_counts = counts(db, a["X-Session-Id"])
    assert a_counts["watch_events"] == 151 and a_counts["videos"] == 65
    b_counts = counts(db, b["X-Session-Id"])
    assert b_counts["watch_events"] == 1 and b_counts["videos"] == 1
    db.rollback()
    assert counts(db, a["X-Session-Id"]) == a_counts


async def test_same_file_reupload_is_idempotent_when_ready(app_client, db, fixture_zip_bytes):
    headers, body = await _fixture_upload(app_client, fixture_zip_bytes)
    db.execute(text("UPDATE jobs SET status = 'ready' WHERE id = :j"), {"j": body["job_id"]})
    db.commit()
    resp = await upload(app_client, headers, fixture_zip_bytes)
    assert resp.status_code == 200
    again = resp.json()
    assert again["reused"] is True and again["job_id"] == body["job_id"]
    assert again["upload_id"] == body["upload_id"]
