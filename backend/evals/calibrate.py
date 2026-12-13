"""Sweep MIN_TOP1_SCORE with the real embedder. Usage: python -m evals.calibrate"""
from __future__ import annotations

import asyncio
import logging
import sys

from evals.harness import build_context, close_context, load_cases, run_case

IN_DATA = ("workouts", "games", "yoga-followup")
OUT_DATA = ("car", "knitting", "pasta")
DEFAULT = 0.40


def best_threshold(in_scores: list[float], out_scores: list[float]) -> tuple[float, int, int]:
    total = len(in_scores) + len(out_scores)
    grid = [round(0.25 + 0.01 * i, 2) for i in range(31)]
    scored: list[tuple[float, int]] = []
    for t in grid:
        if any(s < t for s in in_scores):  # an in-data question would be rejected
            continue
        scored.append((t, sum(s >= t for s in in_scores) + sum(s < t for s in out_scores)))
    if not scored:  # no threshold keeps every in-data question: take the one rejecting the fewest of them
        scored = [(t, sum(s >= t for s in in_scores) + sum(s < t for s in out_scores)) for t in grid]
    top = max(c for _, c in scored)
    best = [t for t, c in scored if c == top]
    # ties: keep the value closest to the current default, so the data must force any move
    return round(min(best, key=lambda t: (abs(t - DEFAULT), t)), 2), top, total


async def main() -> int:
    logging.disable(logging.INFO)
    ctx = await build_context(llm="fake", embedder="fastembed",
                              overrides={"MIN_TOP1_SCORE": 0.0, "MIN_ITEM_SCORE": 0.0})
    try:
        cases = {c["id"]: c for c in load_cases()}
        scores: dict[str, float] = {}
        for cid in (*IN_DATA, *OUT_DATA):
            res = await run_case(cases[cid], ctx)
            scores[cid] = res.retrieval_top1 if res.retrieval_top1 is not None else 0.0
            print(f"top1 {cid}={scores[cid]:.3f}")
    finally:
        await close_context(ctx)
    t, correct, total = best_threshold([scores[c] for c in IN_DATA], [scores[c] for c in OUT_DATA])
    print(f"best_min_top1={t:.2f} correct={correct}/{total}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
