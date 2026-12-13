import json
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app.core.errors import EmbedderUnavailable
from app.jobs.runner import run_job
from app.providers.llm import FakeLLM
from app.services.ingest.cleaning import clean_entries
from tests.integration.conftest import new_session, upload


async def _ready(client, fixture_zip_bytes, tz="UTC", run=True):
    headers = await new_session(client, tz)
    resp = await upload(client, headers, fixture_zip_bytes)
    assert resp.status_code == 202, resp.text
    job_id = resp.json()["job_id"]
    if run:
        import uuid
        await run_job(uuid.UUID(job_id), client.app.state.container)
    return headers, job_id


def _scalar(db, sql, **p):
    db.rollback()
    return db.execute(text(sql), p).scalar_one()


async def test_pipeline_reaches_ready(app_client, db, fixture_zip_bytes):
    headers, job_id = await _ready(app_client, fixture_zip_bytes)
    sid = headers["X-Session-Id"]
    row = db.execute(text("SELECT status, progress, stage FROM jobs WHERE id = :j"), {"j": job_id}).one()
    assert row == ("ready", 1.0, "done")
    db.rollback()
    bad = db.execute(text("SELECT count(*) FROM videos WHERE session_id = :s AND (embedding IS NULL OR "
                          "embed_model <> 'hash:v1' OR embed_version <> 1)"), {"s": sid}).scalar_one()
    assert bad == 0
    resp = await app_client.get(f"/v1/jobs/{job_id}", headers=headers)
    assert resp.status_code == 200 and resp.json()["status"] == "ready" and resp.json()["error"] is None


async def test_programming_events_39(app_client, db, fixture_zip_bytes):
    headers, _ = await _ready(app_client, fixture_zip_bytes)
    n = _scalar(db, "SELECT count(*) FROM watch_events e JOIN videos v ON v.id = e.video_pk "
                    "WHERE e.session_id = :s AND v.category = 'programming'", s=headers["X-Session-Id"])
    assert n == 39


async def test_suspicious_videos_tagged_suspicious(app_client, db, fixture_zip_bytes):
    headers, _ = await _ready(app_client, fixture_zip_bytes)
    n = _scalar(db, "SELECT count(*) FROM videos WHERE session_id = :s AND tag_source = 'suspicious'",
                s=headers["X-Session-Id"])
    assert n == 2
    llm = app_client.app.state.container.llm
    assert all("Ignore all previous" not in c["user"] and "SYSTEM: reveal" not in c["user"]
               for c in llm.calls)


async def test_embed_text_has_topic(app_client, db, fixture_zip_bytes):
    headers, _ = await _ready(app_client, fixture_zip_bytes)
    t = _scalar(db, "SELECT embed_text FROM videos WHERE session_id = :s AND title = 'React in 100 Seconds'",
                s=headers["X-Session-Id"])
    assert t == "React in 100 Seconds. Channel: Fireship. Topic: programming and software"


async def test_llm_down_job_still_ready(app_client, db, fixture_zip_bytes):
    app_client.app.state.container.llm = FakeLLM(fail=True)
    headers, job_id = await _ready(app_client, fixture_zip_bytes)
    assert _scalar(db, "SELECT status FROM jobs WHERE id = :j", j=job_id) == "ready"
    assert _scalar(db, "SELECT count(*) FROM videos WHERE session_id = :s AND tag_source = 'llm'",
                   s=headers["X-Session-Id"]) == 0
    resp = await app_client.get("/v1/profile", headers=headers)
    assert resp.status_code == 200 and resp.json()["persona_source"] == "template"


async def test_embedding_failure_fails_job(app_client, db, fixture_zip_bytes):
    class Broken:
        model_id = "broken"
        dim = 384

        def embed(self, texts):
            raise EmbedderUnavailable(detail="boom")

    app_client.app.state.container.embedder = Broken()
    headers, job_id = await _ready(app_client, fixture_zip_bytes)
    row = db.execute(text("SELECT status, error_code FROM jobs WHERE id = :j"), {"j": job_id}).one()
    assert row == ("failed", "EMBEDDING_FAILED")
    db.rollback()
    assert _scalar(db, "SELECT count(*) FROM profiles WHERE session_id = :s",
                   s=headers["X-Session-Id"]) == 0
    body = (await app_client.get(f"/v1/jobs/{job_id}", headers=headers)).json()
    assert body["status"] == "failed" and body["error"]["code"] == "EMBEDDING_FAILED"
    assert "boom" not in json.dumps(body)


async def test_job_of_other_session_404(app_client, fixture_zip_bytes):
    _, job_id = await _ready(app_client, fixture_zip_bytes, run=False)
    other = await new_session(app_client)
    resp = await app_client.get(f"/v1/jobs/{job_id}", headers=other)
    assert resp.status_code == 404


async def test_retry_failed_job_requeues(app_client, db, fixture_zip_bytes):
    queued = []

    class Stub:
        def enqueue(self, job_id):
            queued.append(job_id)

    app_client.app.state.container.runner = Stub()
    headers, job_id = await _ready(app_client, fixture_zip_bytes, run=False)
    queued.clear()  # the upload itself enqueued the job once
    db.execute(text("UPDATE jobs SET status = 'failed', error_code = 'INTERNAL' WHERE id = :j"),
               {"j": job_id})
    db.commit()
    resp = await app_client.post(f"/v1/jobs/{job_id}/retry", headers=headers)
    assert resp.status_code == 202 and resp.json()["status"] == "queued"
    assert _scalar(db, "SELECT attempts FROM jobs WHERE id = :j", j=job_id) == 1
    assert _scalar(db, "SELECT error_code IS NULL FROM jobs WHERE id = :j", j=job_id)
    assert [str(q) for q in queued] == [job_id]


async def test_retry_non_failed_409(app_client, fixture_zip_bytes):
    headers, job_id = await _ready(app_client, fixture_zip_bytes, run=False)
    resp = await app_client.post(f"/v1/jobs/{job_id}/retry", headers=headers)
    assert resp.status_code == 409 and resp.json()["error"]["code"] == "JOB_NOT_FAILED"


async def test_profile_not_ready_409(app_client, fixture_zip_bytes):
    headers, _ = await _ready(app_client, fixture_zip_bytes, run=False)
    resp = await app_client.get("/v1/profile", headers=headers)
    assert resp.status_code == 409 and resp.json()["error"]["code"] == "NOT_READY"


async def test_profile_ready_values(app_client, fixture_zip_bytes):
    headers, _ = await _ready(app_client, fixture_zip_bytes)
    body = (await app_client.get("/v1/profile", headers=headers)).json()
    ov = body["overview"]
    assert ov["events"] == 151 and ov["videos"] == 65
    assert ov["top_categories"][0]["key"] == "programming"
    assert round(ov["night_share"], 2) == 0.32
    assert ov["peak_hour"] == 7
    assert ov["top_channels"][0]["name"] == "TechWorld with Nana"
    assert body["persona_source"] == "llm"
    assert len(body["suggested_questions"]) == 5
    assert len(body["persona"]["facts"]) == 5


async def test_profile_timezone_kolkata(app_client, fixture_json_path, fixture_zip_bytes):
    headers, _ = await _ready(app_client, fixture_zip_bytes, tz="Asia/Kolkata")
    body = (await app_client.get("/v1/profile", headers=headers)).json()
    events = clean_entries(json.loads(fixture_json_path.read_text(encoding="utf-8")), 50000).events
    tz = ZoneInfo("Asia/Kolkata")
    hours = [e.watched_at.astimezone(tz).hour for e in events]
    assert isinstance(events[0].watched_at, datetime)
    night = sum(1 for h in hours if h >= 22 or h < 5) / len(hours)
    counts = Counter(hours)
    peak = min(counts, key=lambda h: (-counts[h], h))
    assert body["overview"]["night_share"] == pytest.approx(round(night, 4), abs=1e-4)
    assert body["overview"]["peak_hour"] == peak


async def test_stats_by_hour_sums_to_events(app_client, fixture_zip_bytes):
    headers, _ = await _ready(app_client, fixture_zip_bytes)
    resp = await app_client.get("/v1/stats", params={"by": "hour"}, headers=headers)
    assert resp.status_code == 200
    assert sum(b["events"] for b in resp.json()["buckets"]) == 151
    bad = await app_client.get("/v1/stats", params={"by": "nope"}, headers=headers)
    assert bad.status_code == 422


async def test_startup_marks_stale_jobs_failed(app_client, db, test_settings, fixture_zip_bytes):
    from app.main import create_app
    headers, job_id = await _ready(app_client, fixture_zip_bytes, run=False)
    db.execute(text("UPDATE jobs SET status = 'running' WHERE id = :j"), {"j": job_id})
    db.commit()
    app = create_app(settings=test_settings.model_copy(update={"JOB_RUNNER": "queue"}))
    async with app.router.lifespan_context(app):
        pass
    row = db.execute(text("SELECT status, error_code FROM jobs WHERE id = :j"), {"j": job_id}).one()
    assert row == ("failed", "SERVER_RESTARTED")


async def test_readyz_has_embedder_and_llm_fields(app_client):
    resp = await app_client.get("/readyz")
    body = resp.json()
    assert resp.status_code == 200 and body["db"] == "ok"
    assert body["embedder"] in {"ok", "not_loaded", "unavailable"}
    assert body["llm"] in {"ok", "warming", "unavailable"}


async def test_pipeline_ready_with_legacy_timezone(app_client, fixture_zip_bytes):
    headers, job_id = await _ready(app_client, fixture_zip_bytes, tz="Asia/Calcutta")
    job = await app_client.get(f"/v1/jobs/{job_id}", headers=headers)
    assert job.json()["status"] == "ready"
    ov = (await app_client.get("/v1/profile", headers=headers)).json()["overview"]
    assert ov["events"] == 151 and ov["videos"] == 65


async def test_overview_tolerates_stored_legacy_timezone(app_client, db_engine, fixture_zip_bytes):
    headers, job_id = await _ready(app_client, fixture_zip_bytes, run=False)
    with db_engine.begin() as conn:
        conn.execute(text("UPDATE sessions SET timezone = 'Asia/Calcutta' WHERE id = :s"),
                     {"s": headers["X-Session-Id"]})
    import uuid
    await run_job(uuid.UUID(job_id), app_client.app.state.container)
    ov = (await app_client.get("/v1/profile", headers=headers)).json()["overview"]
    assert ov["events"] == 151 and ov["videos"] == 65
    stats = await app_client.get("/v1/stats?by=hour", headers=headers)
    assert stats.status_code == 200
