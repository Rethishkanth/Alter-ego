"""Persona card and suggested questions."""
from __future__ import annotations

import json
import logging
import re
import uuid

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import LLMBadOutput, LLMUnavailable
from app.prompts.persona import PERSONA_SYSTEM, build_persona_user
from app.providers.llm import LLM
from app.providers.llm_json import generate_json
from app.repo.models import Video
from app.taxonomy import CATEGORIES, SENSITIVE_CATEGORIES

logger = logging.getLogger("app.analysis.persona")

_DIAGNOSIS = re.compile(r"(?i)\byou (are|seem|might be) (depressed|anxious|bipolar|adhd|autistic|lonely)\b")


class PersonaCard(BaseModel):
    voice: str
    facts: list[str]
    catchphrase: str


def persona_check(card: BaseModel) -> list[str]:
    problems: list[str] = []
    if len(card.facts) != 5:  # type: ignore[attr-defined]
        problems.append("facts must contain exactly 5 strings")
    if len(card.voice) > 300:  # type: ignore[attr-defined]
        problems.append("voice too long")
    if any(len(f) > 160 for f in card.facts):  # type: ignore[attr-defined]
        problems.append("a fact is too long")
    if len(card.catchphrase.split()) > 8:  # type: ignore[attr-defined]
        problems.append("catchphrase too long")
    blob = " ".join([card.voice, card.catchphrase, *card.facts])  # type: ignore[attr-defined]
    if _DIAGNOSIS.search(blob):
        problems.append("contains a diagnosis phrase")
    return problems


def _calm(text: str) -> str:
    """Exclamation marks are shouty for this product; the model ignores the prompt rule now and then."""
    text = re.sub(r"\s*!+", ".", text.strip())
    return re.sub(r"\.{2,}", ".", text)


def calm_card(card: dict) -> dict:
    return {"voice": _calm(card["voice"]), "facts": [_calm(f) for f in card["facts"]],
            "catchphrase": _calm(card["catchphrase"]).rstrip(".")}


def persona_examples(db: Session, session_id: uuid.UUID, overview: dict) -> list[str]:
    lines: list[str] = []
    for cat in overview.get("top_categories", []):
        key = cat["key"]
        if key in SENSITIVE_CATEGORIES or len(lines) >= 15:
            continue
        rows = db.execute(select(Video.title, Video.channel, Video.watch_count)
                          .where(Video.session_id == session_id, Video.category == key,
                                 Video.suspicious.is_(False))
                          .order_by(Video.watch_count.desc(), Video.last_watched_at.desc()).limit(2)).all()
        for title, channel, wc in rows:
            if len(lines) >= 15:
                break
            lines.append(f'{len(lines) + 1}. "{title[:120]}" by {channel or "unknown"} '
                         f'[{CATEGORIES[key]}, watched {wc}x]')
    return lines


def template_card(overview: dict) -> dict:
    night = overview.get("night_share", 0)
    peak = overview.get("peak_hour")
    voice = ("Playful and curious, a bit of a night owl." if night >= 0.25
             else "Upbeat and curious, an early riser with a long watch list.")
    facts = [f"You watched {overview['events']} videos across {overview['channels']} channels."]
    facts.append(f"That is about {overview['per_active_day']} videos on each active day.")
    safe = [c for c in overview.get("top_categories", []) if c["key"] not in SENSITIVE_CATEGORIES]
    if safe:
        top = safe[0]
        facts.append(f"Your top topic is {top['label']} at {round(top['share'] * 100)}% of watches.")
    else:
        facts.append(f"You were active on {overview['active_days']} different days.")
    if overview.get("top_channels"):
        ch = overview["top_channels"][0]
        facts.append(f"Your most watched channel is {ch['name']} with {ch['events']} watches.")
    else:
        facts.append("Your watching is spread across many channels.")
    facts.append(f"About {round(night * 100)}% of your watching happens late at night.")
    if peak is not None:
        facts[1] = (f"Your busiest hour is {peak:02d}:00, and you average "
                    f"{overview['per_active_day']} videos a day.")
    return {"voice": voice, "facts": facts[:5], "catchphrase": "One more video, then sleep."}


async def build_persona(llm: LLM, overview: dict, examples: list[str], retries: int) -> tuple[dict, str]:
    stats = {k: overview[k] for k in ("events", "videos", "channels", "active_days", "per_active_day",
                                      "top_categories", "top_channels", "night_share", "peak_hour")}
    # sensitive categories are never named to the model
    stats["top_categories"] = [c for c in stats["top_categories"] if c["key"] not in SENSITIVE_CATEGORIES]
    try:
        card, _, _ = await generate_json(llm, system=PERSONA_SYSTEM,
                                         user=build_persona_user(json.dumps(stats), examples),
                                         schema=PersonaCard, retries=retries, max_tokens=400,
                                         temperature=0.6, check=persona_check)
        return calm_card(card.model_dump()), "llm"  # type: ignore[attr-defined]
    except (LLMBadOutput, LLMUnavailable) as exc:
        logger.warning("persona_fallback code=%s", exc.code)
        return template_card(overview), "template"


def suggested_questions(overview: dict) -> list[str]:
    cats = overview.get("top_categories", [])
    chans = overview.get("top_channels", [])
    top = cats[0]["label"] if cats else "videos"
    qs = [f"How many {top} videos did I watch?"]
    qs.append(f"How much do I watch {chans[0]['name']}?" if chans else "Which channels do I watch most?")
    qs.append("What time of day do I usually watch?")
    qs.append("What do I never watch?")
    second = cats[1]["label"] if len(cats) > 1 else "music"
    qs.append(f"Do I watch {second} videos?")
    return qs
