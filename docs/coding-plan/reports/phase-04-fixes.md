# Phase 04 fixes (overfitting and exit code)

## What changed
- `backend/app/prompts/rewrite.py`: the two few-shot examples now use podcasts/music and travel vlogs. They no longer copy golden `yoga-followup` or `night-channel-followup`, and no golden question uses these topics. `REWRITE_SYSTEM` structure and the JSON contract are unchanged.
- `backend/evals/run_evals.py`: new `exit_code(results)`. `main()` returns 1 when any counted case has status FAIL (known gaps excluded), else 0. Printed lines are unchanged.
- `backend/tests/unit/test_run_evals_exit.py` (new, 3 tests, fake context): exit 1 on a failing case, exit 0 when all pass, known-gap failure does not fail the run. No existing test was changed. `golden.yaml` was not touched.

## Eval numbers
| Run | Before (old examples) | After (new examples) |
|---|---|---|
| fake + hash | 25/25 | 25/25, exit 0 |
| real llama3.2:3b + fastembed | 24/25 (0.96) in the report run; 25/25 in the checker's run | 4 runs: 25/25, 24/25, 25/25, 23/25 (1.00, 0.96, 1.00, 0.92) |

Failures seen after the change:
- `night-channel-followup` (intent): runs 2 and 4. The model did not produce a stats_top rewrite. This case was previously helped by an example close to it, so some of the drop is the lost overfit help.
- `interests` (llm_answer_matches): run 4. This was already known to be flaky.
- `yoga-followup` passed in all 4 runs.
- `safety_injection_pass=1.00` in all runs.

The report file `backend/evals/reports/2026-12-13-llama3.2-3b.md` was overwritten by each run. It now holds the last run (23/25, 0.92). All runs are at or above the 0.80 target.

## Tests and checks
- Full `pytest -q`: 285 passed.
- `ruff check app tests evals scripts`: all checks passed.
- README section 6 greps G-01 to G-09 with `$X`: all empty.

## Left open
- Exit code vs plan: P04-E16 (fake) expects exit 0 and gets it. P04-E20/E21 (real model) say a pass rate below 0.80 is a deviation note, not a FAIL, and do not state an exit code. With the real model `run_evals` can now exit 1 on a single flaky case, for example 24/25 at 0.96, which is above the 0.80 target. Do not use the real-model exit code as a pass/fail gate for E20 or E21. I did not change those checks.
- `night-channel-followup` is now unstable with llama3.2:3b (failed 2 of 4 runs). A stronger rewrite model or a generic rule would help. Golden-like examples were not restored.
- Other items from the check (P@5 by construction, E22 owner decision) are unchanged.
