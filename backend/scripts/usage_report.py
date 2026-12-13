"""Usage report from SQL only (no message text is read).
Usage: python -m scripts.usage_report [--db test|dev]"""
from __future__ import annotations

import argparse
import sys

from sqlalchemy import create_engine, text

from app.core.config import get_settings, normalize_db_url

_ASSISTANT = "FROM messages WHERE role = 'assistant'"


def _table(headers: list[str], rows: list[tuple]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join("n/a" if c is None else str(c) for c in row) + " |" for row in rows]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scripts.usage_report")
    parser.add_argument("--db", choices=["test", "dev"], default="dev")
    args = parser.parse_args(argv)
    settings = get_settings()
    url = settings.TEST_DATABASE_URL if args.db == "test" else settings.DATABASE_URL
    engine = create_engine(normalize_db_url(url))
    with engine.connect() as conn:
        def run(sql: str) -> list[tuple]:
            return [tuple(r) for r in conn.execute(text(sql)).all()]

        sections = [
            ("Turns by intent", _table(["intent", "turns"], run(
                f"SELECT coalesce(intent, 'n/a'), count(*) {_ASSISTANT} GROUP BY 1 ORDER BY 2 DESC, 1"))),
            ("Turns by grounding", _table(["grounding", "turns"], run(
                f"SELECT coalesce(grounding, 'n/a'), count(*) {_ASSISTANT} GROUP BY 1 ORDER BY 2 DESC, 1"))),
            ("Turns by generated_by", _table(["generated_by", "turns"], run(
                f"SELECT coalesce(generated_by, 'n/a'), count(*) {_ASSISTANT} "
                "GROUP BY 1 ORDER BY 2 DESC, 1"))),
            ("Latency (ms)", _table(["p50", "p95"], run(
                "SELECT round(percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms)::numeric, 0), "
                "round(percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms)::numeric, 0) "
                f"{_ASSISTANT}"))),
            ("Mean tokens", _table(["mean_prompt_tokens", "mean_completion_tokens"], run(
                "SELECT round(avg(prompt_tokens)::numeric, 1), round(avg(completion_tokens)::numeric, 1) "
                f"{_ASSISTANT}"))),
            ("Thumbs-down rate by intent and prompt version", _table(
                ["intent", "prompt_version", "rated", "thumbs_down", "rate"], run(
                    "SELECT coalesce(m.intent, 'n/a'), f.prompt_version, count(*), "
                    "count(*) FILTER (WHERE f.rating = -1), "
                    "round(count(*) FILTER (WHERE f.rating = -1)::numeric / count(*), 2) "
                    "FROM feedback f JOIN messages m ON m.id = f.message_id GROUP BY 1, 2 ORDER BY 1, 2"))),
        ]
    engine.dispose()
    for title, table in sections:
        print(f"### {title}\n\n{table}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
