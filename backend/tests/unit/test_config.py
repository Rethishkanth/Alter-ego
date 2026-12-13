import pytest

from app.core.config import Settings, normalize_db_url


def _make(**kw):
    return Settings(_env_file=None, **kw)


def test_port_5432_rejected():
    for url in ("postgresql+psycopg://u@127.0.0.1:5432/x", "postgresql+psycopg://u@localhost:5432/x",
                "postgresql+psycopg://u@127.0.0.1/x"):
        with pytest.raises(ValueError, match="Refusing port 5432"):
            _make(DATABASE_URL=url)
        with pytest.raises(ValueError, match="Refusing port 5432"):
            _make(TEST_DATABASE_URL=url)


def test_port_5432_allowed_with_flag():
    s = _make(DATABASE_URL="postgresql+psycopg://u@127.0.0.1:5432/x", ALLOW_PORT_5432=True)
    assert "5432" in s.DATABASE_URL


def test_docker_host_db_5432_allowed():
    s = _make(DATABASE_URL="postgresql+psycopg://alterego@db:5432/alterego")
    assert "@db:5432" in s.DATABASE_URL


def test_env_prefix_is_AE(monkeypatch):
    monkeypatch.setenv("AE_LLM_MODEL", "some-model:1b")
    monkeypatch.setenv("LLM_MODEL", "wrong")
    assert _make().LLM_MODEL == "some-model:1b"


def test_env_file_is_env_app_not_env():
    env_file = str(Settings.model_config["env_file"]).replace("\\", "/")
    assert env_file.endswith(".env.app")
    assert not env_file.endswith("/.env")


def test_postgres_scheme_normalized():
    assert normalize_db_url("postgres://u@h/x") == "postgresql+psycopg://u@h/x"
    assert normalize_db_url("postgresql://u@h/x") == "postgresql+psycopg://u@h/x"
    assert normalize_db_url("postgresql+psycopg://u@h/x") == "postgresql+psycopg://u@h/x"
