import uuid

from tests.integration.conftest import counts, new_session, upload


async def test_create_session_and_me(app_client):
    resp = await app_client.post("/v1/sessions", json={"timezone": "Asia/Kolkata"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["timezone"] == "Asia/Kolkata"
    me = await app_client.get("/v1/sessions/me", headers={"X-Session-Id": body["session_id"]})
    assert me.status_code == 200
    assert me.json() == {"session_id": body["session_id"], "timezone": "Asia/Kolkata",
                         "state": "empty", "latest_job_id": None}


async def test_missing_session_header_401(app_client):
    resp = await app_client.get("/v1/sessions/me")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "SESSION_INVALID"


async def test_unknown_session_401(app_client):
    resp = await app_client.get("/v1/sessions/me", headers={"X-Session-Id": str(uuid.uuid4())})
    assert resp.status_code == 401
    resp = await app_client.get("/v1/sessions/me", headers={"X-Session-Id": "not-a-uuid"})
    assert resp.status_code == 401


async def test_bad_timezone_422(app_client):
    resp = await app_client.post("/v1/sessions", json={"timezone": "Mars/Olympus"})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_session_id_in_query_is_ignored(app_client):
    headers = await new_session(app_client)
    sid = headers["X-Session-Id"]
    resp = await app_client.get(f"/v1/sessions/me?session_id={sid}")
    assert resp.status_code == 401


async def test_delete_session_cascades(app_client, db, fixture_zip_bytes):
    headers = await new_session(app_client)
    resp = await upload(app_client, headers, fixture_zip_bytes)
    assert resp.status_code == 202
    sid = headers["X-Session-Id"]
    assert counts(db, sid)["watch_events"] == 151
    resp = await app_client.delete("/v1/sessions/me", headers=headers)
    assert resp.status_code == 204
    db.rollback()
    assert all(v == 0 for v in counts(db, sid).values())


async def test_legacy_timezone_name_is_resolved_on_create(app_client, db):
    resp = await app_client.post("/v1/sessions", json={"timezone": "Asia/Calcutta"})
    assert resp.status_code == 201
    assert resp.json()["timezone"] == "Asia/Kolkata"
