async def test_error_envelope_shape(app_client):
    resp = await app_client.get("/v1/nope")
    assert resp.status_code == 404
    err = resp.json()["error"]
    assert err["code"] == "NOT_FOUND"
    assert set(err) >= {"code", "message", "retryable", "request_id"}


async def test_no_exception_text_in_500(app_client):
    async def boom():
        raise RuntimeError("boom-secret-123")

    app_client.app.add_api_route("/_test_boom", boom)
    resp = await app_client.get("/_test_boom")
    assert resp.status_code == 500
    assert "boom-secret-123" not in resp.text
    assert resp.json()["error"]["code"] == "INTERNAL"


async def test_request_id_header_present(app_client):
    resp = await app_client.get("/healthz")
    assert resp.status_code == 200 and resp.json() == {"status": "ok"}
    assert len(resp.headers["X-Request-ID"]) == 16


async def test_readyz_db_ok(app_client):
    resp = await app_client.get("/readyz")
    assert resp.status_code == 200
    assert resp.json()["db"] == "ok"
