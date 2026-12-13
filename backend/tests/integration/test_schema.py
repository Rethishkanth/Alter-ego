from sqlalchemy import text


def test_migration_creates_tables_and_vector_extension(db):
    names = {r[0] for r in db.execute(text(
        "select table_name from information_schema.tables where table_schema='public'"))}
    assert {"sessions", "uploads", "jobs", "videos", "watch_events", "profiles", "messages",
            "feedback"} <= names
    exts = {r[0] for r in db.execute(text("select extname from pg_extension"))}
    assert "vector" in exts
