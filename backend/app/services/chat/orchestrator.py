"""One chat turn: validate, dedup, safety, rewrite, route, tools, answer, guard, store, log."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.container import Container
from app.core.errors import AppError, LLMBadOutput, LLMUnavailable, NotReady
from app.core.timezones import resolve_timezone
from app.prompts import PROMPT_VERSION  # noqa: F401  (stored with feedback, imported for clarity)
from app.prompts.chat import ChatAnswer, build_chat_system, build_chat_user
from app.providers.llm_json import generate_json
from app.repo.models import Job, Message, Profile, Video, WatchEvent
from app.repo.models import Session as SessionRow
from app.services.chat import preference as pref
from app.services.chat import tools
from app.services.chat.dialogue import (
    classify_reply,
    detect_repair,
    is_bare_reply,
    is_bare_why,
    is_bare_yes_no,
    previous_question,
)
from app.services.chat.output_guard import check_answer, filter_citations
from app.services.chat.retrieval import regrade, relevance_gate, search_videos
from app.services.chat.rewrite import is_follow_up, rewrite
from app.services.chat.router import PREFERENCE, is_injection_attempt, route, smalltalk_kind, top_dimension
from app.services.chat.safety import (
    ABOUT_AVATAR_REPLY,
    CLARIFY_REPLY,
    INJECTION_REPLY,
    NO_OFFER_REPLY,
    SAFETY_REPLY,
    SMALLTALK_REPLIES,
    WHY_WHAT_REPLY,
)
from app.services.chat.slots import Filters, extract_filters, extract_preference_topic
from app.services.chat.templates import count_phrase, hour_label, render_template
from app.taxonomy import CATEGORIES, SENSITIVE_CATEGORIES

logger = logging.getLogger("app.chat")

_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_TOPIC_STOP = {
    "how", "many", "much", "often", "did", "does", "the", "and", "for", "videos", "video", "watch", "watched",
    "watching", "times", "time", "have", "was", "are", "you", "with", "that", "this", "from", "about",
    "total",
    "number", "count", "percent", "share", "youtube", "ever", "any", "what", "which", "when", "last", "week",
    "month", "year", "today", "yesterday", "since", "channel", "channels", "night", "morning", "evening",
    "afternoon", "weekend", "weekday", "weekends", "weekdays", "late",
}


class InvalidMessage(AppError):
    code, http_status, retryable = "VALIDATION_ERROR", 422, False
    user_message = "Please send a message between 1 and 500 characters."


@dataclass
class ChatTurn:
    message_id: uuid.UUID
    answer: str
    intent: str
    grounding: str
    citations: list[dict]
    generated_by: str
    trace: dict = field(default_factory=dict)
    offer: dict | None = None  # {"type", "topic"} while the twin waits for a yes or no


def clean_message(message: str) -> str:
    text = _CONTROL.sub(" ", message)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cc" or ch in "\t")
    return " ".join(text.split())


# ----- database helpers (sync; called through asyncio.to_thread) -----

def public_offer(raw: dict | None) -> dict | None:
    """What the API shows of an open offer: its kind and topic, never the stored evidence."""
    return {"type": raw["type"], "topic": raw["topic"]} if raw else None


def _turn_from_row(row: Message) -> ChatTurn:
    return ChatTurn(message_id=row.id, answer=row.text, intent=row.intent or "search",
                    grounding=row.grounding or "none", citations=list(row.citations or []),
                    generated_by=row.generated_by or "static", trace={"deduplicated": True},
                    offer=public_offer(row.pending_offer))


def _find_existing(db: Session, session_id: uuid.UUID, client_msg_id: uuid.UUID) -> ChatTurn | None:
    user = db.execute(select(Message).where(Message.session_id == session_id,
                                            Message.client_msg_id == client_msg_id)).scalar_one_or_none()
    if user is None:
        return None
    reply = db.execute(select(Message).where(
        Message.session_id == session_id, Message.role == "assistant", Message.created_at > user.created_at)
        .order_by(Message.created_at).limit(1)).scalar_one_or_none()
    if reply is None:  # a crashed turn left an orphan question: forget it and answer again
        db.execute(delete(Message).where(Message.id == user.id))
        db.commit()
        return None
    return _turn_from_row(reply)


def _require_ready(db: Session, session_id: uuid.UUID) -> None:
    job = db.execute(select(Job).where(Job.session_id == session_id)
                     .order_by(Job.created_at.desc()).limit(1)).scalar_one_or_none()
    if job is None or job.status != "ready":
        raise NotReady(detail="latest job is not ready")


def _load_context(db: Session, session_id: uuid.UUID, memory: int) -> dict:
    sess = db.get(SessionRow, session_id)
    profile = db.get(Profile, session_id)
    if profile is None:
        raise NotReady(detail="profile missing")
    anchor = db.execute(select(func.max(WatchEvent.watched_at)).where(
        WatchEvent.session_id == session_id)).scalar_one()
    channels = {c for (c,) in db.execute(select(Video.channel_norm).where(
        Video.session_id == session_id, Video.channel_norm.is_not(None)).distinct()).all()}
    rows = db.execute(select(Message).where(Message.session_id == session_id)
                      .order_by(Message.created_at.desc()).limit(memory)).scalars().all()
    history = [{"role": m.role, "text": m.text} for m in reversed(rows)]
    latest = rows[0] if rows else None  # an offer stays open only until the next message
    offer = latest.pending_offer if latest is not None and latest.role == "assistant" else None
    return {"pending_offer": offer, "tz": resolve_timezone(db, sess.timezone), "overview": profile.overview,
            "persona": profile.persona_card,
            "anchor": anchor or datetime.now(timezone.utc), "channels": channels, "history": history}


def _store(db: Session, session_id: uuid.UUID, client_msg_id: uuid.UUID, question: str, user_at: datetime,
           reply: dict) -> uuid.UUID:
    assistant_at = max(datetime.now(timezone.utc), user_at + timedelta(milliseconds=1))
    assistant = Message(id=reply.get("message_id"), session_id=session_id, role="assistant",
                        text=reply["answer"], intent=reply["intent"], pending_offer=reply.get("offer"),
                        grounding=reply["grounding"], citations=reply["citations"],
                        generated_by=reply["generated_by"], llm_model=reply.get("llm_model"),
                        prompt_tokens=reply.get("prompt_tokens"),
                        completion_tokens=reply.get("completion_tokens"),
                        latency_ms=reply.get("latency_ms"), retrieval_top1=reply.get("retrieval_top1"),
                        created_at=assistant_at)
    db.add(Message(session_id=session_id, role="user", text=question, client_msg_id=client_msg_id,
                   created_at=user_at))
    db.add(assistant)
    db.commit()
    return assistant.id


# ----- stats building -----

def _describe_filters(filters: Filters, tz: str) -> dict:
    out: dict[str, Any] = {}
    if "category" in filters:
        out["category"] = CATEGORIES.get(filters["category"], filters["category"])
    for key in ("channel", "mood"):
        if key in filters:
            out[key] = filters[key]  # type: ignore[literal-required]
    if "date_from" in filters:
        out["from"] = filters["date_from"].date().isoformat()
    if "date_to" in filters:
        out["to"] = filters["date_to"].date().isoformat()
    if "hours" in filters:
        out["local_hours"] = f"{filters['hours'][0]}:00-{filters['hours'][1]}:59"
    if "weekdays" in filters:
        out["weekdays"] = "weekend" if filters["weekdays"] == [5, 6] else "weekdays"
    return out


def _topic_text(message: str, filters: Filters) -> str | None:
    if filters:
        return None
    words = [w for w in re.findall(r"[^\W\d_]{3,}", message.lower()) if w not in _TOPIC_STOP]
    words = [w for w in words if w not in {"did", "does", "ever"}]
    return " ".join(words) or None


def _pct(share: float) -> int:
    return round(100 * share)


def _label_for(dimension: str, key: str) -> str:
    return CATEGORIES.get(key, key) if dimension == "category" else key


def _limit_from(message: str) -> int:
    m = re.search(r"(?i)\btop\s+(\d{1,2})\b", message)
    return int(m.group(1)) if m else 5


def run_tools(db: Session, session_id: uuid.UUID, ctx: dict, intent: str, message: str,
              filters: Filters) -> dict:
    tz = ctx["tz"]
    overview = ctx["overview"]
    if intent == "stats_count":
        topic = _topic_text(message, filters)
        res = tools.count_events(db, session_id, tz, filters, topic)
        examples = res.pop("examples")
        described = _describe_filters(filters, tz)
        phrase = count_phrase(res["count"], described, topic)
        fact = (f"The user watched {phrase}, which is {_pct(res['share'])}% of their {res['total']} "
                "total watches")
        stats = {"count": res["count"], "total": res["total"], "share": res["share"], "filters": described,
                 "topic": topic, "phrase": phrase, "fact": fact}
        evidence = [{"video_id": e["video_id"], "title": e["title"], "channel": e["channel"]}
                    for e in examples]
        return {"stats": stats, "evidence": evidence, "grounding": "exact"}
    if intent == "stats_top":
        dim = top_dimension(message)
        items = tools.top_items(db, session_id, tz, dim, filters, _limit_from(message))
        stats = {"dimension": dim,
                 "items": [{"key": i["key"], "label": _label_for(dim, i["key"]), "events": i["events"],
                            "share": i["share"]} for i in items],
                 "filters": _describe_filters(filters, tz),
                 "fact": "Top by watches: " + ", ".join(
                     f"{_label_for(dim, i['key'])} ({i['events']})" for i in items)}
        return {"stats": stats, "evidence": [], "grounding": "exact"}
    if intent == "stats_time":
        hours = tools.time_breakdown(db, session_id, tz, "hour", filters)
        ranked = sorted(hours, key=lambda h: (-h["events"], h["bucket"]))
        stats = {"peak_hour": ranked[0]["bucket"] if ranked else overview.get("peak_hour"),
                 "night_share": overview.get("night_share", 0.0),
                 "top_hours": [{"hour": h["bucket"], "events": h["events"]} for h in ranked[:3]],
                 "filters": _describe_filters(filters, tz)}
        night_pct = _pct(stats["night_share"])
        if stats["peak_hour"] is not None:
            stats["peak_label"] = hour_label(stats["peak_hour"])
        stats["fact"] = (f"The busiest hour is {stats.get('peak_label', 'unknown')} and {night_pct}% of all "
                         "watching happens late at night")
        return {"stats": stats, "evidence": [], "grounding": "exact"}
    if intent == "compare":
        anchor = ctx["anchor"]
        b = (anchor - timedelta(days=30), anchor + timedelta(seconds=1))
        a = (b[0] - timedelta(days=90), b[0])
        res = tools.compare_periods(db, session_id, tz, "category", a, b)

        def conv(rows: list[dict]) -> list[dict]:
            return [{"key": r["key"], "label": _label_for("category", r["key"]),
                     "before_pct": _pct(r["a_share"]), "recent_pct": _pct(r["b_share"])} for r in rows]

        up, down = conv(res["increases"]), conv(res["decreases"])
        moves = [f"{r['label']} {r['before_pct']}% to {r['recent_pct']}%" for r in (up[:2] + down[:2])]
        stats = {"before_events": res["a_total"], "recent_events": res["b_total"],
                 "thin_data": res["thin_data"], "increases": up, "decreases": down,
                 "fact": "Share of watching, earlier to recent: " + (", ".join(moves) or "no change")}
        return {"stats": stats, "evidence": [], "grounding": "exact",
                "template": {"thin_data": res["thin_data"], "increases": res["increases"],
                             "decreases": res["decreases"]}}
    if intent == "absence":
        keys = tools.absent_categories(db, session_id, tz)
        shown = [k for k in keys if k not in SENSITIVE_CATEGORIES]
        labels = [CATEGORIES[k] for k in shown][:5]
        stats = {"categories": keys, "labels": labels, "fact": "Almost never watched: " + ", ".join(labels)}
        return {"stats": stats, "evidence": [], "grounding": "exact", "template": {"categories": shown}}
    if intent in ("summary", "opinion"):
        top = overview.get("top_categories", [])
        cats = [{"label": c["label"], "share_pct": _pct(c["share"])} for c in top
                if c["key"] not in SENSITIVE_CATEGORIES][:3]
        stats = {"events": overview.get("events"), "videos": overview.get("videos"),
                 "channels": overview.get("channels"), "active_days": overview.get("active_days"),
                 "per_active_day": overview.get("per_active_day"), "top_categories": cats,
                 "top_channels": overview.get("top_channels", [])[:3],
                 "night_share_pct": _pct(overview.get("night_share", 0.0))}
        return {"stats": stats, "evidence": [], "grounding": "exact"}
    raise ValueError(f"no tools for intent {intent!r}")


# ----- the turn -----

def _evidence_id(item: dict, index: int) -> str:
    return item.get("video_id") or f"pk:{item.get('video_pk', index)}"


def _citation(item: dict) -> dict:
    return {"video_id": item.get("video_id"), "title": item["title"], "channel": item.get("channel"),
            "watch_count": item.get("watch_count"), "last_watched": item.get("last_watched"),
            "score": item.get("score")}


_NO_MATCH = re.compile(r"(?i)(couldn't find|could not find|can't find|didn't find|no direct|don't see|"
                       r"do not see|not something|no evidence|haven't watched|not directly related|"
                       r"might not be|nothing (?:in|about|from|that))")


async def _answer(container: Container, ctx: dict, intent: str, effective: str, stats: dict,
                  evidence: list[dict], template_data: dict, reply: dict, trace: dict,
                  fixed_citations: list[dict] | None = None) -> int:
    """LLM answer with the output guard; falls back to the intent's template. Returns the LLM time in ms."""
    s = container.settings
    ids = {_evidence_id(it, i): it for i, it in enumerate(evidence)}
    system = build_chat_system(ctx["persona"])
    user_prompt = build_chat_user(ctx["history"], json.dumps(stats, ensure_ascii=False, default=str),
                                  evidence, effective, intent)

    # numbers inside the evidence titles ("React in 100 Seconds") are allowed in the answer too
    guard_stats = {**stats, "_titles": [str(it.get("title", "")) for it in evidence]}

    def guard(obj: Any) -> list[str]:
        return check_answer(obj.answer, intent=intent, stats=guard_stats, evidence_ids=set(ids),
                            max_words=s.MAX_ANSWER_WORDS)

    t_llm = time.perf_counter()
    trace["llm_calls"] += 1
    try:
        obj, result, _ = await generate_json(
            container.llm, system=system, user=user_prompt, schema=ChatAnswer, retries=s.LLM_JSON_RETRIES,
            max_tokens=s.CHAT_MAX_TOKENS, temperature=s.CHAT_TEMPERATURE, check=guard)
    except (LLMBadOutput, LLMUnavailable) as exc:
        trace["llm_failure"] = exc.code
        try:
            answer = render_template(intent, template_data)
        except Exception as err:
            raise LLMUnavailable(detail="no template for intent") from err
        reply.update(answer=answer, generated_by="template")
        if fixed_citations is not None:
            reply["citations"] = fixed_citations
        elif intent == "search":
            reply["citations"] = [_citation(it) for it in ids.values() if not it.get("suspicious")][:3]
        return int((time.perf_counter() - t_llm) * 1000)
    kept, dropped = filter_citations(obj.cited_video_ids, set(ids))  # type: ignore[attr-defined]
    trace["dropped_citations"] = dropped
    cited = [k for k in kept if not ids[k].get("suspicious")]
    if not cited and intent == "search":
        cited = [k for k, it in ids.items() if not it.get("suspicious")][:3]
    answer = obj.answer.strip()  # type: ignore[attr-defined]
    citations = [_citation(ids[k]) for k in cited]
    if fixed_citations is not None:
        citations = fixed_citations
    elif intent == "search" and _NO_MATCH.search(answer):
        # The model itself says nothing fits: showing sources or a "based on N videos" chip would mislead.
        citations = []
        reply["grounding"] = "none"
        trace["citations_dropped_no_match"] = True
    reply.update(answer=answer, generated_by="llm", citations=citations, llm_model=result.model,
                 prompt_tokens=result.prompt_tokens, completion_tokens=result.completion_tokens)
    return int((time.perf_counter() - t_llm) * 1000)


async def _tool_turn(db: Session, container: Container, session_id: uuid.UUID, ctx: dict, intent: str,
                     effective: str, filters: Filters, reply: dict, trace: dict) -> tuple[int, int]:
    """Run the tools for one intent and produce the answer. Returns (llm_ms, retrieval_kept)."""
    s = container.settings
    kept = 0
    if intent == "search":
        found = await asyncio.to_thread(search_videos, db, session_id, container.embedder, effective,
                                        filters, s, ctx["tz"])
        grounding, stats, evidence = found["grounding"], {}, found["items"]
        reply["retrieval_top1"] = found["top1"]
        if evidence and not filters:  # nothing but neighbours: they must share a word or score high
            evidence = relevance_gate(effective, evidence, s)
            if len(evidence) != len(found["items"]):
                trace["relevance_dropped"] = len(found["items"]) - len(evidence)
                grounding = regrade(evidence, s)
        kept = len(evidence)
        trace["items"] = evidence
        template_data = {"grounding": grounding, "items": evidence, "overview": ctx["overview"]}
        for item in evidence:
            item["category_label"] = CATEGORIES.get(item.get("category") or "other", "other")
    else:
        out = await asyncio.to_thread(run_tools, db, session_id, ctx, intent, effective, filters)
        stats, grounding, evidence = out["stats"], out["grounding"], out["evidence"]
        template_data = {**stats, **out.get("template", {}), "overview": ctx["overview"]}
    trace["tool"] = stats
    trace["grounding"] = grounding
    reply.update(intent=intent, grounding=grounding)
    if intent == "search" and grounding == "none":
        reply.update(answer=render_template("search", template_data), generated_by="template")
        return 0, kept
    llm_ms = await _answer(container, ctx, intent, effective, stats, evidence, template_data, reply, trace)
    return llm_ms, kept


_ACK_DECLINE = "No worries. Ask me something else whenever."


def _evidence_items(titles: list[dict]) -> list[dict]:
    return [{**t, "category_label": CATEGORIES.get(t.get("category") or "other", "other")} for t in titles]


async def _preference_turn(db: Session, container: Container, session_id: uuid.UUID, ctx: dict, topic: str,
                           effective: str, reply: dict, trace: dict) -> int:
    """Count the evidence in code, decide the verdict in code, let the model only phrase it."""
    s = container.settings
    found = await asyncio.to_thread(search_videos, db, session_id, container.embedder, topic, {}, s,
                                    ctx["tz"])
    reply["retrieval_top1"] = found["top1"]
    ev = await asyncio.to_thread(pref.gather_evidence, db, session_id, topic, ctx["overview"], found["items"])
    trace.update(tool=ev, grounding="exact", verdict=ev["verdict"], topic=topic)
    citations: list[dict] = []  # sources come only after the user says yes or why (the explain turn)
    reply.update(intent=PREFERENCE, grounding="exact")
    llm_ms = await _answer(container, ctx, "preference", effective, pref.verdict_stats(ev), [], ev, reply,
                           trace, fixed_citations=citations)
    spoken = reply["answer"].rstrip()
    if spoken[-1] not in ".!?":
        spoken += "."
    reply["answer"] = f"{spoken} {pref.OFFER_TEXT}"
    reply["offer"] = pref.offer_payload(ev, reply["message_id"])
    return llm_ms


async def _explain_turn(container: Container, ctx: dict, offer: dict, reply: dict, trace: dict) -> int:
    """The user said yes to "want to know why?": explain from the stored evidence, no new search."""
    ev = offer["evidence"]
    trace.update(tool=ev, grounding="exact", verdict=ev["verdict"], topic=ev["topic"], offer_accepted=True)
    titles = ev["titles"] if ev["verdict"] != "none" else []
    citations = [_citation({**t, "score": None}) for t in titles]
    reply.update(intent="preference_explain", grounding="exact")
    if ev["verdict"] == "none":
        # What they watch instead is a plain list from the overview: the template says it best and cannot
        # invent channels (the 3B model did), so no model call is spent here.
        reply.update(answer=pref.explain_text(ev), generated_by="template")
        return 0
    return await _answer(container, ctx, "preference_explain", f"why does the twin think about {ev['topic']}",
                         pref.explain_stats(ev), _evidence_items(titles), ev, reply, trace,
                         fixed_citations=citations)


async def handle_turn(db: Session, container: Container, session_id: uuid.UUID, message: str,
                      client_msg_id: uuid.UUID) -> ChatTurn:
    s = container.settings
    started = time.perf_counter()
    user_at = datetime.now(timezone.utc)
    question = clean_message(message)
    if not 1 <= len(question) <= 500:
        raise InvalidMessage(detail="message length out of range")

    existing = await asyncio.to_thread(_find_existing, db, session_id, client_msg_id)
    if existing is not None:
        return existing
    await asyncio.to_thread(_require_ready, db, session_id)

    trace: dict[str, Any] = {"rewrite_used": False, "llm_calls": 0}
    reply: dict[str, Any] = {
        "intent": "search", "grounding": "none", "citations": [], "generated_by": "static",
        "llm_model": None, "prompt_tokens": None, "completion_tokens": None, "retrieval_top1": None}
    reply["message_id"] = uuid.uuid4()
    llm_ms = kept = 0
    ack = ""

    def finish_static(answer: str, intent: str, generated_by: str = "static",
                      grounding: str = "none") -> None:
        reply.update(answer=answer, intent=intent, generated_by=generated_by, grounding=grounding)

    raw_intent = route(question)
    if raw_intent == "safety":
        finish_static(SAFETY_REPLY, "safety", "safety")
    elif is_injection_attempt(question):
        finish_static(INJECTION_REPLY, "about_avatar")
    else:
        ctx = await asyncio.to_thread(_load_context, db, session_id, s.MEMORY_MESSAGES)
        effective = question
        offer = ctx["pending_offer"]
        repair = detect_repair(question)  # "No, that's wrong" is a complaint, not a decline
        answer_kind = classify_reply(question) if offer and repair is None else "other"
        if answer_kind == "accept":
            trace["offer_reply"] = "accept"
            llm_ms = await _explain_turn(container, ctx, offer, reply, trace)
            effective = ""
        elif answer_kind == "decline":
            trace["offer_reply"] = "decline"
            finish_static(_ACK_DECLINE, "preference_decline", grounding="n/a")
            effective = ""
        elif offer is None and repair is None and is_bare_why(question):
            # nothing is open to explain, and the model must not invent a question for it
            finish_static(WHY_WHAT_REPLY, "smalltalk", grounding="n/a")
            effective = ""
        elif offer is None and repair is None and is_bare_yes_no(question):
            # A lone "yes" with no open offer: the model must not guess what it answers (it once rewrote
            # it into the previous question).
            finish_static(NO_OFFER_REPLY, "smalltalk", grounding="n/a")
            effective = ""
        elif repair is not None:
            target = repair.restated or previous_question(ctx["history"])
            trace["repair"] = True
            if target is None:
                finish_static(CLARIFY_REPLY, "search")
                effective = ""
            else:
                effective = target
                topic = extract_preference_topic(target)
                ack = f"Fair, you asked about {topic}." if topic else "Fair, let me try that again."
        elif (raw_intent not in ("smalltalk", "about_avatar", "opinion", PREFERENCE)
              and not is_bare_reply(question)
              and is_follow_up(question, ctx["history"])):
            rewritten = await rewrite(container.llm, question, ctx["history"],
                                      max_tokens=s.REWRITE_MAX_TOKENS)
            trace["llm_calls"] += 1
            if rewritten is not None:
                effective = rewritten
                trace.update(rewrite_used=True, rewritten=rewritten)
            elif len(question.split()) <= 3:
                finish_static(CLARIFY_REPLY, "search")
                effective = ""
        if effective:
            intent = route(effective)
            filters = extract_filters(effective, channels_norm=ctx["channels"], tz=ctx["tz"],
                                      anchor=ctx["anchor"])
            trace.update(intent=intent, filters=filters)
            if intent == "about_avatar":
                finish_static(ABOUT_AVATAR_REPLY, intent)
            elif intent == "smalltalk":
                finish_static(SMALLTALK_REPLIES[smalltalk_kind(effective) or "greeting"], intent)
            elif intent == "safety":
                finish_static(SAFETY_REPLY, "safety", "safety")
            elif intent == PREFERENCE:
                topic = extract_preference_topic(effective) or effective
                llm_ms = await _preference_turn(db, container, session_id, ctx, topic, effective, reply,
                                                trace)
            else:
                llm_ms, kept = await _tool_turn(db, container, session_id, ctx, intent, effective, filters,
                                                reply, trace)
            if ack and reply.get("generated_by") in ("llm", "template"):
                body = reply["answer"]
                reply["answer"] = f"{ack} {body[:1].upper()}{body[1:]}"

    reply["latency_ms"] = int((time.perf_counter() - started) * 1000)
    try:
        message_id = await asyncio.to_thread(_store, db, session_id, client_msg_id, question, user_at, reply)
    except IntegrityError:
        db.rollback()
        again = await asyncio.to_thread(_find_existing, db, session_id, client_msg_id)
        if again is None:
            raise
        return again
    trace.update(intent=reply["intent"], llm_ms=llm_ms, retrieval_top1=reply["retrieval_top1"])
    logger.info("chat_turn intent=%s grounding=%s generated_by=%s retrieval_top1=%s retrieval_kept=%d "
                "llm_model=%s prompt_tokens=%s completion_tokens=%s llm_ms=%d rewrite_used=%s "
                "dropped_citations=%s", reply["intent"], reply["grounding"], reply["generated_by"],
                reply["retrieval_top1"], kept, reply["llm_model"], reply["prompt_tokens"],
                reply["completion_tokens"], llm_ms, trace["rewrite_used"], trace.get("dropped_citations", 0))
    return ChatTurn(message_id=message_id, answer=reply["answer"], intent=reply["intent"],
                    grounding=reply["grounding"], citations=reply["citations"],
                    generated_by=reply["generated_by"], trace=trace, offer=public_offer(reply.get("offer")))
