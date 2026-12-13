import json
import uuid

from sqlalchemy import text

from app.jobs.runner import run_job
from app.providers.llm import FakeLLM
from app.services.scorecard.render_png import sanitize_payload
from tests.integration.conftest import new_session, upload


async def _ready(client, fixture_zip_bytes, tz="UTC"):
    headers = await new_session(client, tz)
    resp = await upload(client, headers, fixture_zip_bytes)
    assert resp.status_code == 202, resp.text
    await run_job(uuid.UUID(resp.json()["job_id"]), client.app.state.container)
    return headers


async def test_scorecard_not_ready_409(app_client, fixture_zip_bytes):
    headers = await new_session(app_client)
    assert (await app_client.get("/v1/scorecard", headers=headers)).status_code == 409
    resp = await upload(app_client, headers, fixture_zip_bytes)
    assert resp.status_code == 202  # job queued, runner off: still not ready
    for path in ("/v1/scorecard", "/v1/scorecard.png"):
        r = await app_client.get(path, headers=headers)
        assert r.status_code == 409 and r.json()["error"]["code"] == "NOT_READY"


async def test_fixture_archetype(app_client, fixture_zip_bytes):
    headers = await _ready(app_client, fixture_zip_bytes)
    resp = await app_client.get("/v1/scorecard", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["archetype"]["key"] == "comfort_rewatcher"
    assert body["archetype"]["trait"]["key"] == "self_improver"
    assert [s["key"] for s in body["slides"]] == ["intro", "top_categories", "night_owl", "binge", "streak",
                                                   "loyalty_or_explorer", "mood_mix", "rewatch", "archetype"]
    assert body["captions_source"] == "llm" and body["headline"] == "Wrapped, made locally"


async def test_fixture_metrics(app_client, fixture_zip_bytes):
    headers = await _ready(app_client, fixture_zip_bytes)
    m = (await app_client.get("/v1/scorecard", headers=headers)).json()["metrics"]
    assert m["events"] == 151 and m["unique_videos"] == 65
    assert m["most_rewatched"]["watch_count"] == 7
    assert round(m["night_share"], 2) == 0.32


async def test_png_route_attachment(app_client, fixture_zip_bytes):
    headers = await _ready(app_client, fixture_zip_bytes)
    resp = await app_client.get("/v1/scorecard.png", headers=headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert "attachment" in resp.headers["content-disposition"]
    assert resp.headers["cache-control"] == "private, no-store"
    assert resp.content.startswith(b"\x89PNG")


async def test_png_payload_has_no_session_titles(app_client, db, fixture_zip_bytes):
    headers = await _ready(app_client, fixture_zip_bytes)
    await app_client.get("/v1/scorecard", headers=headers)
    sid = headers["X-Session-Id"]
    db.rollback()
    titles = [r[0] for r in db.execute(text("SELECT title FROM videos WHERE session_id = :s"), {"s": sid})]
    assert len(titles) == 65
    card = db.execute(text("SELECT scorecard FROM profiles WHERE session_id = :s"), {"s": sid}).scalar_one()
    blob = json.dumps(sanitize_payload(card))
    assert not [t for t in titles if t in blob]
    assert "Ignore all previous" not in blob and "SYSTEM: reveal" not in blob


async def test_captions_cached_no_second_llm_call(app_client, fixture_zip_bytes):
    headers = await _ready(app_client, fixture_zip_bytes)
    container = app_client.app.state.container
    container.llm = FakeLLM(handler=container.llm.handler)
    first = await app_client.get("/v1/scorecard", headers=headers)
    assert first.status_code == 200 and len(container.llm.calls) == 1
    second = await app_client.get("/v1/scorecard", headers=headers)
    await app_client.get("/v1/scorecard.png", headers=headers)
    assert second.json() == first.json() and len(container.llm.calls) == 1
