"""Golden-set tests. Fake LLM + hash embedder check the `fake` level; `models` tests add the real embedder."""
import pytest
import pytest_asyncio

from app.core.config import Settings
from app.core.errors import EmbedderUnavailable
from app.providers.embeddings import FastEmbedder
from app.services.chat import tools
from evals import ground_truth
from evals.harness import build_context, close_context, load_cases, run_case

pytestmark = [pytest.mark.db, pytest.mark.asyncio(loop_scope="module")]

CASES = load_cases()
IDS = [c["id"] for c in CASES]


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def hash_ctx():
    ctx = await build_context(llm="fake", embedder="hash")
    yield ctx
    await close_context(ctx)


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def model_ctx():
    models_dir = Settings(_env_file=None).MODELS_DIR
    probe = FastEmbedder("sentence-transformers/all-MiniLM-L6-v2", models_dir, allow_download=False)
    try:
        probe.load()
    except EmbedderUnavailable:
        pytest.skip("fastembed model files are missing in AE_MODELS_DIR")
    ctx = await build_context(llm="fake", embedder="fastembed")
    yield ctx
    await close_context(ctx)


@pytest.mark.parametrize("case", CASES, ids=IDS)
async def test_golden_case_fake_level(case, hash_ctx):
    result = await run_case(case, hash_ctx)
    assert result.failed == [], (result.id, result.failed, result.answer)


@pytest.mark.models
@pytest.mark.parametrize("case", CASES, ids=IDS)
async def test_golden_case_real_embedder(case, model_ctx):
    result = await run_case(case, model_ctx)
    assert result.failed == [], (result.id, result.failed, result.answer)


async def test_tools_match_independent_ground_truth(hash_ctx):
    truth = ground_truth.compute("UTC")
    ctx = hash_ctx
    with ctx.factory() as db:
        sid = ctx.session_id
        assert tools.count_events(db, sid, "UTC", {"category": "programming"})["count"] == 39
        assert tools.count_events(db, sid, "UTC", {"category": "programming"})["count"] == \
            truth["programming_events"]
        assert tools.count_events(db, sid, "UTC", {})["total"] == truth["events"] == 151
        top = tools.top_items(db, sid, "UTC", "channel", {}, 3)
        assert (top[0]["key"], top[0]["events"]) == (truth["top_channel"], truth["top_channel_events"])
        hours = tools.time_breakdown(db, sid, "UTC", "hour", {})
        peak = sorted(hours, key=lambda h: (-h["events"], h["bucket"]))[0]["bucket"]
        assert peak == truth["peak_hour"] == 7
        night = tools.count_events(db, sid, "UTC", {"hours": (22, 4)})
        assert round(night["share"], 4) == truth["night_share"]
        video = tools.top_items(db, sid, "UTC", "video", {}, 1)[0]
        assert (video["key"], video["events"]) == truth["most_rewatched"]
        assert set(tools.absent_categories(db, sid, "UTC")) == set(truth["absent_categories"])
        assert len(tools.top_items(db, sid, "UTC", "channel", {}, 99)) == 10
