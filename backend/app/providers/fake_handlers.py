"""Deterministic handlers for FakeLLM, driven by the fixture tag file."""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path

from app.prompts import detect_kind

_LINE = re.compile(r'^(\d+) \| "(.*)" \| (.*)$')


_EVIDENCE = re.compile(r'^\[([^\]]+)\] "(.*?)" \| channel:', re.MULTILINE)


def _block(user: str, tag: str) -> str:
    m = re.search(rf"<{tag}>\n?(.*?)\n?</{tag}>", user, re.DOTALL)
    return m.group(1) if m else ""


def _first_int(value) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        for item in value:
            found = _first_int(item)
            if found is not None:
                return found
    return None


def _fake_chat_answer(user: str) -> str:
    try:
        stats = json.loads(_block(user, "stats") or "{}")
    except json.JSONDecodeError:
        stats = {}
    evidence = _EVIDENCE.findall(_block(user, "evidence"))
    if stats.get("mode") in ("verdict", "explain") and stats.get("verdict"):
        from app.services.chat import preference  # lazy: keeps this module free of service imports

        ev = {"topic": stats.get("topic", "that"), "verdict": stats["verdict"],
              "videos": stats.get("videos", 0), "count": stats.get("count", 0),
              "share_pct": stats.get("share_pct", 0), "instead": stats.get("instead", []),
              "titles": [{"title": t} for _, t in evidence]}
        text = (preference.verdict_text(ev) if stats["mode"] == "verdict" else preference.explain_text(ev))
        return json.dumps({"answer": text, "cited_video_ids": []})
    number = _first_int(stats)
    if number is not None:
        answer = f"The number is {number}."
    elif evidence:
        answer = f'Here is one: "{evidence[0][1]}".'
    else:
        answer = "I have nothing to add."
    return json.dumps({"answer": answer, "cited_video_ids": [evidence[0][0]] if evidence else []})


def fixture_handler(tags_path: Path) -> Callable[[str, str], str]:
    data = json.loads(Path(tags_path).read_text(encoding="utf-8"))
    by_title = {item["title"][:500].replace('"', "'"): item for item in data["items"]}

    def handler(system: str, user: str) -> str:
        kind = detect_kind(system)
        if kind == "tagging":
            out = []
            for line in user.splitlines():
                m = _LINE.match(line.strip())
                if not m:
                    continue
                item = by_title.get(m.group(2))
                out.append({"i": int(m.group(1)), "category": item["category"] if item else "other",
                            "mood": item["mood"] if item else "neutral"})
            return json.dumps({"items": out})
        if kind == "persona":
            return json.dumps({"voice": "Warm, witty and a little nerdy.",
                               "facts": ["You watch a lot of coding videos.", "Late nights are your thing.",
                                         "You rewatch your favourites.", "Your taste is wide.",
                                         "You love a good tutorial."],
                               "catchphrase": "One more video, then sleep."})
        if kind == "rewrite":
            msg = _block(user, "message")
            if "yoga" in msg.lower():
                question = "Do I watch yoga videos?"
            elif "at night" in msg.lower():
                question = "Which channel do I watch most at night?"
            else:
                question = msg
            return json.dumps({"standalone_question": question})
        if kind == "chat":
            return _fake_chat_answer(user)
        if kind == "captions":
            lines = {}
            for raw in _block(user, "slides").splitlines():
                key, sep, line = raw.partition(": ")
                if sep:
                    lines[key.strip()] = line.strip()
            return json.dumps({"headline": "Wrapped, made locally", "lines": lines})
        return '{"ok": true}'

    return handler
