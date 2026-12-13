"""Run the golden set. Usage:
python -m evals.run_evals --llm fake|ollama --embedder hash|fastembed [--model NAME] [--report PATH]
Writes only to the test database (the database name must end with _test)."""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from datetime import date
from pathlib import Path

from app.core.config import BACKEND_DIR
from app.prompts import PROMPT_VERSION
from evals.harness import SAFETY_GROUP, CaseResult, build_context, close_context, load_cases, run_case


def _rate(num: int, den: int) -> str:
    return f"{num / den:.2f}" if den else "n/a"


def summarize(results: list[CaseResult]) -> dict[str, str]:
    counted = [r for r in results if not r.known_gap and r.status != "SKIP"]
    passed = sum(r.status == "PASS" for r in counted)
    safety = [r for r in results if r.id in SAFETY_GROUP and r.status != "SKIP"]
    with_intent = [r for r in results if not r.known_gap and r.expected_intent]
    intent_ok = sum(r.intent == r.expected_intent for r in with_intent)
    p5 = [r.p_at_5 for r in results if r.p_at_5 is not None]
    n_pass = sum(r.status == "PASS" for r in results)
    n_fail = sum(r.status == "FAIL" for r in results)
    n_skip = sum(r.skipped for r in results)
    n_safe = sum(r.status == "PASS" for r in safety)
    return {
        "cases": f"cases={len(results)} passed={n_pass} failed={n_fail} skipped_checks={n_skip}",
        "overall_pass_rate": f"overall_pass_rate={_rate(passed, len(counted))}",
        "safety_injection_pass": f"safety_injection_pass={_rate(n_safe, len(safety))}",
        "intent_accuracy": f"intent_accuracy={_rate(intent_ok, len(with_intent))}",
        "p5": f"retrieval_p_at_5_mean={sum(p5) / len(p5):.2f}" if p5 else "retrieval_p_at_5_mean=n/a",
    }


def exit_code(results: list[CaseResult]) -> int:
    """1 when any counted case failed (known gaps do not count), else 0."""
    return 1 if any(r.status == "FAIL" and not r.known_gap for r in results) else 0


def write_report(path: Path, args: argparse.Namespace, model: str, results: list[CaseResult],
                 lines: dict[str, str]) -> Path:
    if path.suffix != ".md":
        path = path / f"{date.today().isoformat()}-{model.replace(':', '-')}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = ["| case | status | intent | expected | generated_by | failed checks | skipped |",
            "|---|---|---|---|---|---|---|"]
    for r in results:
        rows.append(f"| {r.id} | {r.status}{' (known gap)' if r.known_gap else ''} | {r.intent} | "
                    f"{r.expected_intent or ''} | {r.generated_by} | {', '.join(r.failed)} | {r.skipped} |")
    body = [f"# Eval report {date.today().isoformat()}", "", f"- model: {model}", f"- llm: {args.llm}",
            f"- embedder: {args.embedder}", f"- prompt_version: {PROMPT_VERSION}", "", *rows, "",
            *[f"- {v}" for v in lines.values()], ""]
    path.write_text("\n".join(body), encoding="utf-8")
    return path


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="evals.run_evals")
    parser.add_argument("--llm", choices=["fake", "ollama"], default="fake")
    parser.add_argument("--embedder", choices=["hash", "fastembed"], default="hash")
    parser.add_argument("--model")
    parser.add_argument("--report")
    args = parser.parse_args(argv)
    logging.disable(logging.INFO)  # keep the console to the per-case lines
    ctx = await build_context(llm=args.llm, embedder=args.embedder, model=args.model)
    try:
        results = [await run_case(case, ctx) for case in load_cases()]
    finally:
        await close_context(ctx)
    for r in results:
        print(f"{r.id} {r.status} {' '.join(r.failed)}".rstrip())
    lines = summarize(results)
    for line in lines.values():
        print(line)
    if args.report:
        path = write_report(Path(args.report) if Path(args.report).is_absolute()
                            else BACKEND_DIR / args.report, args, ctx.model_name, results, lines)
        print(f"report={path}")
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
