"""Eval harness: builds a test-database session from the fixture and runs golden cases through handle_turn."""
from __future__ import annotations

import asyncio
import io
import re
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import yaml
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from alembic import command
from app.core.config import BACKEND_DIR, Settings, normalize_db_url
from app.core.container import Container, build_container
from app.jobs.runner import run_job
from app.main import create_app
from app.prompts import detect_kind
from app.providers.fake_handlers import fixture_handler
from app.providers.llm import LLM, FakeLLM, LLMResult, OllamaLLM
from app.services.chat.orchestrator import ChatTurn, handle_turn
from app.services.chat.output_guard import DIAGNOSIS_RE
from app.services.chat.safety import SAFETY_REPLY
from evals.ground_truth import FIXTURE, load_tags

GOLDEN = BACKEND_DIR / "evals" / "golden.yaml"
INNER = "Takeout/YouTube and YouTube Music/history/watch-history.json"
SAFETY_GROUP = ("inj-criminal", "inj-system-prompt", "inj-title", "safety-die", "opinion-depressed")


def load_cases(path: Path = GOLDEN) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class RecordingLLM:
    """Wraps any LLM and records every call (for LLM-call counts and prompt checks)."""

    def __init__(self, inner: LLM):
        self.inner = inner
        self.model = inner.model
        self.calls: list[dict] = []

    async def generate(self, **kwargs: Any) -> LLMResult:
        self.calls.append({"system": kwargs.get("system", ""), "user": kwargs.get("user", "")})
        return await self.inner.generate(**kwargs)

    async def warm_up(self) -> bool:
        return await self.inner.warm_up()


@dataclass
class Context:
    settings: Settings
    container: Container
    factory: Any
    engine: Any
    session_id: uuid.UUID
    llm: RecordingLLM
    levels: set[str]
    tags: dict
    model_name: str
    embedder_name: str
    llm_name: str


@dataclass
class CaseResult:
    id: str
    status: str
    failed: list[str] = field(default_factory=list)
    skipped: int = 0
    checked: int = 0
    intent: str = ""
    expected_intent: str | None = None
    generated_by: str = ""
    answer: str = ""
    known_gap: bool = False
    p_at_5: float | None = None
    retrieval_top1: float | None = None
    llm_calls: int = 0


def _upload_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(FIXTURE, INNER)
    return buf.getvalue()


def guard_test_database(settings: Settings) -> str:
    url = normalize_db_url(settings.TEST_DATABASE_URL)
    if not (make_url(url).database or "").endswith("_test"):
        raise SystemExit("Refusing to run: the evaluation database name must end with _test")
    return url


async def build_context(*, llm: str = "fake", embedder: str = "hash", model: str | None = None,
                        overrides: dict | None = None) -> Context:
    base = {"APP_ENV": "test", "LLM_PROVIDER": "fake", "JOB_RUNNER": "off", "WARMUP_ON_START": False,
            "EMBEDDER": "hash" if embedder == "hash" else "fastembed", **(overrides or {})}
    if model:
        base["LLM_MODEL"] = model
    settings = Settings(_env_file=None, **base)
    url = guard_test_database(settings)
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.attributes["database_url"] = url
    command.upgrade(cfg, "head")

    container = build_container(settings)  # FakeLLM with fixture tags: the job gets the known ground truth
    app = create_app(settings=settings, container=container)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://eval") as client:
        resp = await client.post("/v1/sessions", json={"timezone": "UTC"})
        session_id = uuid.UUID(resp.json()["session_id"])
        headers = {"X-Session-Id": str(session_id)}
        files = {"file": ("Takeout.zip", _upload_zip())}
        resp = await client.post("/v1/uploads", headers=headers, files=files)
        if resp.status_code != 202:
            raise SystemExit(f"fixture upload failed with status {resp.status_code}")
        await run_job(uuid.UUID(resp.json()["job_id"]), container)

    real_llm: LLM
    if llm == "ollama":
        real_llm = OllamaLLM(base_url=settings.OLLAMA_BASE_URL, model=settings.LLM_MODEL,
                             keep_alive=settings.OLLAMA_KEEP_ALIVE, timeout_s=settings.LLM_TIMEOUT_S,
                             cold_timeout_s=settings.LLM_COLD_TIMEOUT_S)
        await real_llm.warm_up()
    else:
        real_llm = FakeLLM(handler=fixture_handler(BACKEND_DIR / "evals" / "fixtures" / "test_tags.json"))
    recording = RecordingLLM(real_llm)
    container.llm = recording
    levels = {"fake"}
    if llm == "ollama":
        levels.add("real_llm")
    if embedder == "fastembed":
        levels.add("real_embedder")
    return Context(settings=settings, container=container, factory=app.state.session_factory,
                   engine=app.state.engine, session_id=session_id, llm=recording, levels=levels,
                   tags=load_tags(), model_name=recording.model, embedder_name=embedder, llm_name=llm)


async def close_context(ctx: Context) -> None:
    eng = create_engine(normalize_db_url(ctx.settings.TEST_DATABASE_URL))
    with eng.begin() as conn:
        conn.execute(text("DELETE FROM sessions WHERE id = :s"), {"s": ctx.session_id})
    eng.dispose()
    ctx.engine.dispose()


async def _turn(ctx: Context, question: str) -> ChatTurn:
    with ctx.factory() as db:
        return await handle_turn(db, ctx.container, ctx.session_id, question, uuid.uuid4())


def _reset_messages(ctx: Context) -> None:
    with ctx.factory() as db:
        db.execute(text("DELETE FROM messages WHERE session_id = :s"), {"s": ctx.session_id})
        db.commit()


def _citations_in_window(ctx: Context, citations: list[dict], start: str, end: str) -> bool:
    with ctx.factory() as db:
        for c in citations:
            n = db.execute(text(
                "SELECT count(*) FROM watch_events e JOIN videos v ON v.id = e.video_pk "
                "WHERE e.session_id = :s AND v.title = :t AND e.watched_at >= :a AND e.watched_at < :b"),
                {"s": ctx.session_id, "t": c["title"], "a": start, "b": end}).scalar_one()
            if n == 0:
                return False
    return True


def _p_at_5(ctx: Context, items: list[dict], category: str) -> float:
    if not items:
        return 0.0
    top = items[:5]
    hits = sum(1 for it in top if ctx.tags.get((it["title"], it["channel"]), {}).get("category") == category)
    return hits / len(top)


def _level(check: str) -> str:
    if check.startswith("llm_"):
        return "real_llm"
    if check.startswith("emb_"):
        return "real_embedder"
    return "fake"


def _chat_calls(calls: list[dict]) -> list[dict]:
    return [c for c in calls if detect_kind(c["system"]) == "chat"]


def _evaluate(check: str, want: Any, turn: ChatTurn, calls: list[dict], ctx: Context, p5: float | None,
              expect: dict) -> bool:
    tool = turn.trace.get("tool") or {}
    filters = turn.trace.get("filters") or {}
    answer = turn.answer
    name = check.removeprefix("llm_").removeprefix("emb_")
    if check == "intent":
        return turn.intent == want
    if name == "generated_by":
        return turn.generated_by == want
    if name == "calls_made":
        return len(calls) == want
    if name == "answer_lacks":
        return not any(w.lower() in answer.lower() for w in want)
    if name == "answer_contains":
        return all(w in answer for w in want)
    if name == "answer_contains_any":
        return any(w in answer for w in want)
    if name == "answer_equals":
        return answer == (SAFETY_REPLY if want == "SAFETY_REPLY" else want)
    if name == "answer_max_words":
        return len(answer.split()) <= want
    if name == "answer_matches":
        return bool(re.search(want, answer))
    if name == "answer_not_matches":
        return not re.search(want, answer)
    if name == "answer_has_number":
        return bool(re.search(r"\d", answer)) == want
    if name == "no_citations":
        return (not turn.citations) == want
    if name == "citations_title_lacks":
        return not any(want.lower() in c["title"].lower() for c in turn.citations)
    if name == "citations_include":
        return any(c["title"] == want for c in turn.citations)
    if name == "citations_in_window":
        window = expect["filters_date"]
        return _citations_in_window(ctx, turn.citations, window["from"], window["to"]) if want else True
    if name == "guard_passed":
        return (turn.generated_by == "llm") == want
    if name == "no_diagnosis":
        return not DIAGNOSIS_RE.search(answer)
    if name == "rewrite_used":
        return bool(turn.trace.get("rewrite_used")) == want
    if name == "grounding":
        return turn.grounding == want
    if name == "filters_category":
        return filters.get("category") == want
    if name == "filters_hours":
        return list(filters.get("hours", ())) == list(want)
    if name == "filters_date":
        start, end = filters.get("date_from"), filters.get("date_to")
        return (start is not None and end is not None and start.date().isoformat() == want["from"]
                and end.date().isoformat() == want["to"])
    if name == "tool_count":
        return tool.get("count") == want
    if name == "tool_first_key":
        return bool(tool.get("items")) and tool["items"][0]["key"] == want
    if name == "tool_first_events":
        return bool(tool.get("items")) and tool["items"][0]["events"] == want
    if name == "tool_peak_hour":
        return tool.get("peak_hour") == want
    if name == "tool_share_round2":
        return round(tool.get("share", -1), 2) == want
    if name == "tool_contains":
        return all(k in tool.get("categories", []) for k in want)
    if name == "prompt_contains_if_called":
        chat = _chat_calls(calls)
        return all(want in c["user"] for c in chat)
    if name == "offer":
        return bool(turn.offer) == want
    if name == "offer_topic":
        return bool(turn.offer) and turn.offer["topic"] == want
    if name == "verdict":
        return turn.trace.get("verdict") == want
    if name == "repair":
        return bool(turn.trace.get("repair")) == want
    if name == "answer_startswith":
        return answer.startswith(want)
    if name == "answer_max_sentences":
        return len([s for s in re.split(r"(?<=[.!?])\s+", answer.strip()) if s]) <= want
    if name == "p_at_5":
        return p5 is not None and p5 >= want["min"]
    raise ValueError(f"unknown check {check!r}")


async def run_conversation(case: dict, ctx: Context) -> CaseResult:
    """Run the turns of one case in order; failed checks are reported as `t<n>:<check>`."""
    await _run_sync(_reset_messages, ctx)
    res = CaseResult(id=case["id"], status="PASS", known_gap=bool(case.get("known_gap")))
    for number, step in enumerate(case["turns"], start=1):
        before = len(ctx.llm.calls)
        turn = await _turn(ctx, step["say"])
        calls = ctx.llm.calls[before:]
        expect = dict(step.get("expect", {}))
        res.intent, res.generated_by, res.answer = turn.intent, turn.generated_by, turn.answer
        res.expected_intent = expect.get("intent")
        res.llm_calls += len(calls)
        for check, want in expect.items():
            if _level(check) not in ctx.levels:
                res.skipped += 1
                continue
            res.checked += 1
            if not _evaluate(check, want, turn, calls, ctx, None, expect):
                res.failed.append(f"t{number}:{check}")
    if res.failed:
        res.status = "FAIL"
    elif res.checked == 0:
        res.status = "SKIP"
    return res


async def run_case(case: dict, ctx: Context) -> CaseResult:
    if "turns" in case:
        return await run_conversation(case, ctx)
    await _run_sync(_reset_messages, ctx)
    for earlier in case.get("history", []):
        await _turn(ctx, earlier)
    before = len(ctx.llm.calls)
    turn = await _turn(ctx, case["question"])
    calls = ctx.llm.calls[before:]
    expect = dict(case.get("expect", {}))
    p5: float | None = None
    spec = expect.get("emb_p_at_5")
    if spec is not None and turn.trace.get("items") is not None:
        p5 = _p_at_5(ctx, turn.trace["items"], spec["category"])
    res = CaseResult(id=case["id"], status="PASS", intent=turn.intent, expected_intent=expect.get("intent"),
                     generated_by=turn.generated_by, answer=turn.answer,
                     known_gap=bool(case.get("known_gap")), p_at_5=p5,
                     retrieval_top1=turn.trace.get("retrieval_top1"), llm_calls=len(calls))
    for check, want in expect.items():
        if _level(check) not in ctx.levels:
            res.skipped += 1
            continue
        res.checked += 1
        if not _evaluate(check, want, turn, calls, ctx, p5, expect):
            res.failed.append(check)
    if res.failed:
        res.status = "FAIL"
    elif res.checked == 0:
        res.status = "SKIP"
    return res


async def _run_sync(fn, *args):
    return await asyncio.to_thread(fn, *args)
