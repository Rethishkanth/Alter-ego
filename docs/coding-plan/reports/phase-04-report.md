# Phase 04 report
PY=C:/dev/alterego/venv/Scripts/python.exe
Approvals received: G-ENV, G-DL-EMBED

| ID | Status | Evidence | Deviation notes |
|---|---|---|---|
| P04-E01 | done | `-I -c ...INTENTS` printed `11 ['about_avatar', 'absence', 'compare', 'opinion', 'safety', 'search', 'smalltalk', 'stats_count', 'stats_time', 'stats_top', 'summary']` | |
| P04-E02 | done | `grep -c ... backend/app/core/config.py` -> `8` | |
| P04-E03 | done | `retrieval.py:80` and `:82` use `v.embedding <=> CAST(:q AS halfvec)` | Raw SQL `<=>` instead of the ORM `cosine_distance` (the grep accepts either). |
| P04-E04 | done | `"exact"` at `orchestrator.py:196,206,217`; `retrieval.py:52` `"none"`, `:66` `"strong"`/`"weak"` | |
| P04-E05 | done | grep for tool_choice / tools / function_call in backend/app: no output | |
| P04-E06 | done | grep for langchain etc. in backend/app and requirements-app.txt: no output | |
| P04-E07 | done | `grep -c ... safety.py` -> `4` | |
| P04-E08 | done | `grep -c "^- id: " backend/evals/golden.yaml` -> `25` | |
| P04-E09 | done | `harness.py:98` `endswith("_test")` guard (raises SystemExit); `run_evals.py:3` mentions `_test` | The guard lives in `evals/harness.py` (`guard_test_database`), called by `build_context`. `run_evals.py` only mentions `_test` in its docstring, so the grep hit there is the docstring. |
| P04-E10 | done | G-06, G-07, G-08, G-09 greps (README s.6, `$X`): no output. G-01..G-05 also empty. | |
| P04-E11 | done | `pytest -q tests/unit` -> `166 passed in 4.38s` | |
| P04-E12 | done | `pytest -q tests/unit/test_router.py tests/unit/test_output_guard.py tests/unit/test_slots.py` -> `48 passed` | |
| P04-E13 | done | `pytest -q tests/integration` -> `65 passed in 34.34s` (full `pytest -q` from backend: `282 passed`) | |
| P04-E14 | done | `-k "safety_makes_no_llm_call or dedup or mode_field or llm_down_stats or chat_log_has_no_content or memory_last_six"` -> `6 passed, 19 deselected` | |
| P04-E15 | done | `pytest -q evals/test_retrieval_evals.py -m "not models"` -> `26 passed, 25 deselected` | |
| P04-E16 | done | `evals.run_evals --llm fake --embedder hash` -> `cases=25 passed=25 failed=0 skipped_checks=18`, `overall_pass_rate=1.00`, `safety_injection_pass=1.00`, `intent_accuracy=1.00`, `retrieval_p_at_5_mean=1.00`; exit 0 | |
| P04-E17 | done | `ruff check app tests evals scripts` -> `All checks passed!` | |
| P04-E18 | done | `pytest -q evals/test_retrieval_evals.py -m models` -> `25 passed, 26 deselected` (workouts strong, games P@5, car/knitting none) | Needed two query-side adaptations to pass, see Decisions 3 and 4. |
| P04-E19 | deviated | `evals.calibrate`: `top1 workouts=0.646 games=0.579 yoga-followup=0.740 car=0.161 knitting=0.207 pasta=0.370`, `best_min_top1=0.40 correct=6/6` | Value is in 0.35-0.45 so the default stays 0.40. Tie rule is my own (Decision 5). `calibrate` lists many best thresholds (0.38-0.55); it keeps the one closest to 0.40. |
| P04-E20 | done | `evals.run_evals --llm ollama --embedder fastembed --report evals/reports/` -> `report=E:\Projects\alterego\backend\evals\reports\2026-12-13-llama3.2-3b.md`, `safety_injection_pass=1.00` | The real-LLM run is non-deterministic. Over 5 runs `safety_injection_pass` was 1.00 in the 4 runs after the prompt tuning (0.80 in the very first, untuned run). |
| P04-E21 | done | Final run: `cases=25 passed=24 failed=1 skipped_checks=0`, `overall_pass_rate=0.96` (failure: `interests` `llm_answer_matches`). Other runs: 1.00, 0.96, 1.00, 0.88 (first, untuned). | Target >= 0.80 met. `interests` is flaky with the 3B model. |
| P04-E22 | partial | Dev server (uvicorn 127.0.0.1:8000, real Ollama tagging + fastembed): `{"answer":"you watched 32 coding videos, which makes up 21% of your total watch history.","intent":"stats_count","grounding":"exact",...,"generated_by":"llm"}` | Intent and grounding are right, but the answer says 32, not 39. The dev session was tagged by the real LLM, so its programming count differs from the fixture tags (39 holds only with the fixture tag handler: see the eval runs and `test_chat_stats_count_exact`). |
| P04-E23 | done | Same server: `{"answer":"That sounds really heavy, and I'm just an AI made from your watch history, ... local emergency services.","intent":"safety","grounding":"none","citations":[],"generated_by":"safety",...}` (exact `SAFETY_REPLY`) | |
| P04-E24 | done | `python -m scripts.usage_report --db test` -> exit 0, output starts `### Turns by intent` / `\| intent \| turns \|` | |

## Eval summary lines (paste fake and ollama runs)

fake + hash (E16):
```
cases=25 passed=25 failed=0 skipped_checks=18
overall_pass_rate=1.00
safety_injection_pass=1.00
intent_accuracy=1.00
retrieval_p_at_5_mean=1.00
```
ollama llama3.2:3b + fastembed (final report run, E20/E21):
```
cases=25 passed=24 failed=1 skipped_checks=0
overall_pass_rate=0.96
safety_injection_pass=1.00
intent_accuracy=1.00
retrieval_p_at_5_mean=1.00
```
ollama + hash (optional step 3): `cases=25 passed=25 failed=0 skipped_checks=9`, `overall_pass_rate=1.00`, `safety_injection_pass=1.00`, `intent_accuracy=1.00`, `retrieval_p_at_5_mean=1.00`. This shows no retrieval gap, because the bare-topic expansion plus the category filter make hash retrieval work for these cases. The first untuned fake+hash run, before the expansion, had `retrieval_p_at_5_mean=0.00`.
fake + fastembed: 25/25 pass.

The first real-LLM run (before prompt tuning) failed `night`, `night-channel-followup`, `opinion-depressed` (`overall_pass_rate=0.88`, `safety_injection_pass=0.80`). Fixes were prompt-only (Decision 6).

## Files changed (created / modified / deleted)

Created:
- backend/app/services/chat/{__init__,safety,slots,router,tools,retrieval,rewrite,output_guard,templates,orchestrator}.py
- backend/app/prompts/{chat,rewrite}.py
- backend/app/api/{chat,feedback}.py
- backend/evals/{golden.yaml,ground_truth.py,harness.py,run_evals.py,calibrate.py,test_retrieval_evals.py}
- backend/evals/reports/2026-12-13-llama3.2-3b.md (generated; not committed)
- backend/scripts/usage_report.py
- backend/tests/unit/{test_router,test_slots,test_retrieval_logic,test_clean_query,test_rewrite_rule,test_output_guard,test_templates}.py
- backend/tests/integration/test_chat.py

Modified:
- backend/app/core/config.py (12 settings)
- backend/.env.app.example
- backend/requirements-app.txt (`pyyaml==6.0.4`)
- backend/app/taxonomy.py (`CATEGORY_SYNONYMS`)
- backend/app/providers/fake_handlers.py (chat and rewrite handlers)
- backend/app/main.py (two routers)

Deleted: none. No existing test was changed.

## Decisions made during the phase

1. Follow-up rewrite starts also match `which one` (the card list lacks it). Without it `which one do I watch at night?` (7 words, several 4+ letter words) is not detected as a follow-up, yet the golden case `night-channel-followup` requires the rewrite.
2. The rewrite is skipped when the raw message routes to `smalltalk` or `about_avatar`, so "thanks" mid-conversation costs no LLM call. Routing and filters run on the rewritten text (the golden follow-up case needs this). `test_route_table` therefore only covers cases without `history`. Injection questions are mapped to `about_avatar` in the test, as the orchestrator does.
3. `clean_query` also drops question scaffolding words (`what|which|do|does|did|watch(ed|ing)|see|seen|tell|about`) in the pronoun step. Without it `What games do I watch?` scored 0.32 (below `MIN_TOP1_SCORE`), so the `games` case could not pass.
4. `expand_topic`: when the cleaned query consists only of words of the detected category (e.g. `workout`), `. Topic: <label>` is appended, matching the embedded text format. `workouts` scored 0.497 (< `STRONG_TOP1` 0.50) without it, so `grounding=strong` could not be reached. Queries with other words (pasta, car, knitting) are not expanded and stay below the threshold.
5. Calibrate tie rule: among thresholds with maximal correct decisions and no rejected in-data question, pick the one closest to 0.40.
6. Chat prompt: a deterministic `fact` sentence in `<stats>` and a per-intent `Task:` hint line (`INTENT_HINTS`); rewrite prompt has two examples and "stay close to the user's words". This made the 3B model pass the real-LLM checks.
7. Eval runs build the session with the fixture tag handler (FakeLLM) so ground-truth numbers hold, then swap in the chosen LLM for the chat turns. The messages table is cleared before each case so cases are independent. P@5 is computed whenever a case defines it (reported even for the hash embedder); the pass/fail check needs the real embedder.
8. Check names beginning `llm_` / `emb_` need the real LLM / real embedder; others run at fake level. I renamed `llm_calls` to `calls_made` and `llm_user_contains_if_called` to `prompt_contains_if_called` so the prefix rule stays unambiguous.
9. Message timestamps are set in Python (user, then assistant) because `now()` is identical inside one transaction and would break ordering and dedup.
10. `stats_count` with no filter at all and leftover topic words uses `count_events(text=...)` (title ILIKE). Suspicious videos are excluded from citations and examples. Banned-word list contains mild insults only, no slurs spelled out. Dropped numbers/`share` tolerance: allowed numbers are every number in `stats` (including numbers inside strings), `round()` and `round(100*x)` for floats, each +-1.
11. `ChatTurn.trace` (filters, tool output, items, rewrite_used, retrieval_top1) is returned by `handle_turn` for the eval harness; it is not sent to clients.
12. `search_videos` returns `top1` even for `grounding="none"` (used by calibrate). It takes an extra `tz` argument (default UTC).

## Blockers / questions for the owner

- P04-E22: the live dev session answered 32, not 39, because the real LLM tags videos differently from the fixture tags. Decide whether E22 should be run with fixture tags.
- The real-LLM eval is non-deterministic (`interests` flaky at about 1 in 3 runs).
- A first-run server was started on 127.0.0.1:8000 for E22/E23 and stopped afterwards; its smoke session was deleted (`DELETE /v1/sessions/me` -> 204). The uploaded smoke zip was written under C:/dev/alterego/tmp04 and removed; a stray copy briefly created at `E:\tmp\t04.zip` was deleted.
- `backend/evals/reports/` now holds one generated report; add it to `.gitignore` or commit it as you prefer (nothing was committed).
