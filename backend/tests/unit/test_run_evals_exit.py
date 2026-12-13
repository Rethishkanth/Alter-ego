import pytest

from evals import run_evals
from evals.harness import CaseResult


def _patch(monkeypatch, statuses):
    async def fake_build(**_kw):
        class Ctx:
            model_name = "fake"

        return Ctx()

    async def fake_close(_ctx):
        return None

    async def fake_run_case(case, _ctx):
        return CaseResult(id=case, status=statuses[case])

    monkeypatch.setattr(run_evals, "build_context", fake_build)
    monkeypatch.setattr(run_evals, "close_context", fake_close)
    monkeypatch.setattr(run_evals, "run_case", fake_run_case)
    monkeypatch.setattr(run_evals, "load_cases", lambda: list(statuses))


@pytest.mark.asyncio
async def test_exit_1_when_a_case_fails(monkeypatch, capsys):
    _patch(monkeypatch, {"a": "PASS", "b": "FAIL"})
    assert await run_evals.main(["--llm", "fake", "--embedder", "hash"]) == 1
    assert "b FAIL" in capsys.readouterr().out


@pytest.mark.asyncio
async def test_exit_0_when_all_pass(monkeypatch):
    _patch(monkeypatch, {"a": "PASS", "b": "PASS"})
    assert await run_evals.main(["--llm", "fake", "--embedder", "hash"]) == 0


def test_known_gap_failure_does_not_fail_the_run():
    assert run_evals.exit_code([CaseResult(id="x", status="FAIL", known_gap=True)]) == 0
