"""Compare a session's llm-tagged categories with the fixture tags.
Usage: python -m evals.tag_agreement --session <uuid>"""
import argparse
import json
import sys
import uuid
from collections import Counter
from pathlib import Path

from sqlalchemy import select

from app.core.config import get_settings
from app.repo.db import make_engine, make_session_factory
from app.repo.models import Video

TAGS = Path(__file__).resolve().parent / "fixtures" / "test_tags.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True)
    args = parser.parse_args(argv)
    sid = uuid.UUID(args.session)
    items = json.loads(TAGS.read_text(encoding="utf-8"))["items"]
    truth = {(i["title"][:500], i["channel"]): i["category"] for i in items}
    engine = make_engine(get_settings().DATABASE_URL)
    with make_session_factory(engine)() as db:
        rows = db.execute(select(Video.title, Video.channel, Video.category)
                          .where(Video.session_id == sid, Video.tag_source == "llm")).all()
    engine.dispose()
    agree = 0
    confusion: Counter = Counter()
    for title, channel, cat in rows:
        expected = truth.get((title, channel))
        if expected == cat:
            agree += 1
        else:
            confusion[(expected, cat)] += 1
    n = len(rows)
    print(f"llm_tagged={n} agreement={agree / n if n else 0:.2f}")
    for (exp, got), c in confusion.most_common():
        print(f"  expected={exp} got={got} count={c}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
