import io
import zipfile
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from alembic import command
from app.core.config import Settings, normalize_db_url
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[2]
INNER = "Takeout/YouTube and YouTube Music/history/watch-history.json"
TABLES = ("feedback", "messages", "profiles", "watch_events", "videos", "jobs", "uploads", "sessions")


def pytest_collection_modifyitems(items):
    for item in items:
        if "tests/integration" in item.nodeid.replace("\\", "/"):
            item.add_marker(pytest.mark.db)


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    return Settings(_env_file=None, APP_ENV="test", LLM_PROVIDER="fake", EMBEDDER="hash",
                    JOB_RUNNER="off", WARMUP_ON_START=False,
                    STT_ENGINE="fake", TTS_ENGINE="null")


@pytest.fixture(scope="session")
def db_engine(test_settings):
    url = normalize_db_url(test_settings.TEST_DATABASE_URL)
    if not (make_url(url).database or "").endswith("_test"):
        pytest.exit("Refusing to run: test database name must end with _test", returncode=2)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")
    engine = create_engine(url, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture
def db(db_engine):
    with db_engine.begin() as conn:
        conn.execute(text("TRUNCATE sessions CASCADE"))
    with db_engine.connect() as conn:
        yield conn


@pytest_asyncio.fixture
async def app_client(test_settings, db_engine, db):
    app = create_app(settings=test_settings)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        client.app = app  # type: ignore[attr-defined]
        yield client
    app.state.engine.dispose()


async def new_session(client, timezone: str = "UTC") -> dict:
    resp = await client.post("/v1/sessions", json={"timezone": timezone})
    assert resp.status_code == 201
    return {"X-Session-Id": resp.json()["session_id"]}


def zip_bytes(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in members.items():
            zf.writestr(name, content)
    return buf.getvalue()


@pytest.fixture
def fixture_zip_bytes(fixture_json_path) -> bytes:
    return zip_bytes({INNER: fixture_json_path.read_bytes()})


async def upload(client, headers, data: bytes, filename: str = "Takeout.zip"):
    return await client.post("/v1/uploads", headers=headers, files={"file": (filename, data)})


def counts(db, session_id: str) -> dict:
    out = {}
    for table in TABLES:
        col = "id" if table == "sessions" else "session_id"
        out[table] = db.execute(text(f"SELECT count(*) FROM {table} WHERE {col} = :s"),
                                {"s": session_id}).scalar_one()
    return out
