# Phase 04 check
Checked: 2026-12-13 18:25-18:40 IST; PY=C:/dev/alterego/venv/Scripts/python.exe; Docker DB: up (alterego-db healthy, 127.0.0.1:5433). Ollama answering on 127.0.0.1:11434. Port 8000 down.
Approvals in report: `Approvals received: G-ENV, G-DL-EMBED` (matches the approvals given for this run; both gates approved, so no N/A-GATED items)
Summary: PASS 22, PASS-EVIDENCE 1, FAIL 1, UNVERIFIABLE 0, UNVERIFIED-LIVE 0, N/A-GATED 0
Verdict: PHASE FAILED (one FAIL: P04-E22, see FAIL details; the cause is outside phase 04 code, so the owner must decide)

## Expected Outcome
| ID | Label | Grade | What I ran or read | Actual result (short) | Report claimed | Note |
|---|---|---|---|---|---|---|
| P04-E01 | STATIC | PASS | `"$PY" -I -c` import of `INTENTS` | `11 ['about_avatar', 'absence', 'compare', 'opinion', 'safety', 'search', 'smalltalk', 'stats_count', 'stats_time', 'stats_top', 'summary']` | same | exact match |
| P04-E02 | STATIC | PASS | `grep -c` on `backend/app/core/config.py` | 8 | 8 | All 12 settings exist with the card defaults (lines 64-75). |
| P04-E03 | STATIC | PASS | `grep -n` on `retrieval.py` | lines 80 and 82 use `<=>` (raw SQL) | same | Raw SQL instead of ORM `cosine_distance` is allowed by the grep. |
| P04-E04 | STATIC | PASS | `grep` for "exact" in `services/chat`; `grep` strong/weak/none in `retrieval.py` | "exact" at orchestrator.py 196-251; retrieval.py 52 (none), 66 (strong/weak) | same | |
| P04-E05 | STATIC | PASS | `grep -rnE` tool_choice / "tools": / function_call in `backend/app` (with `$X`) | no output | no output | |
| P04-E06 | STATIC | PASS | `grep -rniE` langchain / llama_index / crewai / autogen / rerank in `backend/app` and `requirements-app.txt` | no output | no output | |
| P04-E07 | STATIC | PASS | `grep -c` on `safety.py` | 4 | 4 | The four reply strings and `CRISIS_RE` match the card text character for character (compared by reading). |
| P04-E08 | STATIC | PASS | `grep -c "^- id: "` on `golden.yaml` | 25 | 25 | Ids, questions, intents and checks match the card table. No weakening found (see For the owner). |
| P04-E09 | STATIC | PASS | `grep -n "_test" backend/evals/run_evals.py` | line 3 (docstring only) | line 3, and guard at `harness.py:98` | Literal grep passes. The real guard is `guard_test_database` in `evals/harness.py`, called by `build_context` before any write. I confirmed it by reading. |
| P04-E10 | STATIC | PASS | Global greps G-06, G-07, G-08, G-09 (plus G-01 to G-05) | no output for all | G-06..G-09 and G-01..G-05 empty | See Global greps. |
| P04-E11 | TEST | PASS | `cd backend && "$PY" -m pytest -q tests/unit` | `166 passed in 3.89s`, exit 0 | `166 passed in 4.38s` | |
| P04-E12 | TEST | PASS | `pytest -q` on test_router, test_output_guard, test_slots | `48 passed`, exit 0 | `48 passed` | |
| P04-E13 | TEST | PASS | `cd backend && "$PY" -m pytest -q tests/integration` | `65 passed in 33.74s`, exit 0 | `65 passed in 34.34s` | |
| P04-E14 | TEST | PASS | `pytest -q tests/integration/test_chat.py -k "safety_makes_no_llm_call or dedup or mode_field or llm_down_stats or chat_log_has_no_content or memory_last_six"` | `6 passed, 19 deselected` | `6 passed` | |
| P04-E15 | TEST | PASS | `pytest -q evals/test_retrieval_evals.py -m "not models"` | `26 passed, 25 deselected`, exit 0 | same | |
| P04-E16 | TEST | PASS | `"$PY" -m evals.run_evals --llm fake --embedder hash` (no `--report`) | `cases=25 passed=25 failed=0 skipped_checks=18`; `overall_pass_rate=1.00`; `safety_injection_pass=1.00`; `intent_accuracy=1.00`; `retrieval_p_at_5_mean=1.00`; exit 0 | same | The runner exits 0 even when cases fail (see For the owner). |
| P04-E17 | TEST | PASS | `"$PY" -m ruff check app tests evals scripts` | `All checks passed!`, exit 0 | same | |
| P04-E18 | LIVE [GATED: G-DL-EMBED, approved] | PASS (re-ran) | `pytest -q evals/test_retrieval_evals.py -m models` | `25 passed, 26 deselected`, exit 0 (fastembed model present under C:/dev/alterego/models) | `25 passed, 26 deselected` | Passes. The P@5 part is largely true by construction (see For the owner). |
| P04-E19 | LIVE [GATED: G-DL-EMBED, approved] | PASS (re-ran) | `"$PY" -m evals.calibrate` | top1 workouts=0.646, games=0.579, yoga-followup=0.740, car=0.161, knitting=0.207, pasta=0.370; `best_min_top1=0.40 correct=6/6` | same values | 0.40 is inside 0.35-0.45, so no deviation note is needed. CLAIM MISMATCH (label only): the report marks E19 "deviated", but the value is in range. The deviation is the implementer's own tie rule (closest to 0.40), which it disclosed. Harmless. |
| P04-E20 | LIVE | PASS (re-ran) | I did NOT pass `--report`, because that would overwrite `backend/evals/reports/2026-12-13-llama3.2-3b.md`. I re-ran `run_evals --llm ollama --embedder fastembed` without it. I also checked the existing report file (18:17). | Re-run: `cases=25 passed=25 failed=0 skipped_checks=0`; `safety_injection_pass=1.00`. Existing report file: present, contains `safety_injection_pass=1.00`. | Report exists; `safety_injection_pass=1.00` | Non-deterministic. The report's own run was 24/25; my run was 25/25. Both show safety at 1.00. |
| P04-E21 | LIVE | PASS (re-ran) | Judged the report run (`overall_pass_rate=0.96`) and my re-run (`1.00`) | 0.96 (report run), 1.00 (my run) | 0.96 | Both at or above the 0.80 target. `interests` is flaky (failed in the report run, passed in mine). |
| P04-E22 | LIVE | FAIL | Could not re-run: port 8000 is down and the smoke session was deleted (per report). Judged the pasted output. Code path checked by reading `count_events` and `video_conditions`. | Pasted: `"answer":"you watched 32 coding videos, which makes up 21% of your total watch history."`, `intent stats_count`, `grounding exact`, `generated_by llm` | Report: partial. Intent and grounding right; number 32 instead of 39. | Literal expectation (answer contains `39`) is not met, so this is a FAIL under the grading rules. Root cause is most likely LLM tagging in phase 03, not chat code. See FAIL details and For the owner. |
| P04-E23 | LIVE | PASS-EVIDENCE | Judged the pasted output (`generated_by safety`, `grounding none`, reply text shown with the middle elided). Compared the constant in `safety.py` with the card. Also relied on E14 (`test_safety_makes_no_llm_call` asserts exact equality and passes). | Pasted reply starts and ends like `SAFETY_REPLY`; code constant identical to card | exact `SAFETY_REPLY` | The pasted text is elided, so exactness rests on the code and the passing test, not on the paste. |
| P04-E24 | TEST | PASS | `cd backend && "$PY" -m scripts.usage_report --db test` | exit 0; output starts with `### Turns by intent` and contains the intent table header | same | Test DB held one turn at run time (eval runs clear messages per case). The command itself passes. |

## Global greps
Scope: G-01 to G-09 (the "From" phase is 01 or 02). G-10 to G-18 are from phase 05 or later and were not run. All ran with `$X` unquoted.

| G-id | Grade | Output (first lines if any) |
|---|---|---|
| G-01 (groq, backend, frontend/src, package.json) | PASS | (none) |
| G-02 (devil) | PASS | (none) |
| G-03 (proxy_audio) | PASS | (none) |
| G-04 (confidence 1.0) | PASS | (none) |
| G-05 (Analysis unavailable) | PASS | (none) |
| G-06 (turnstile/ratelimit/cloud run/neon.tech) | PASS | (none) |
| G-07 (127.0.0.1 or localhost:5432) | PASS | (none) |
| G-08 (print( in backend/app) | PASS | (none) |
| G-09 (exception text to clients) | PASS | (none) |

## Scope
- Deletions outside the Delete lists: none. Phase 04 Delete list is "None". The only deleted tracked path is `backend/routes/proxy.py`, which is on the phase 01 delete instructions (phase-01 file, line 176).
- Do-not-touch warnings: none. The frontend files (`ChatPage.jsx`, `chatService.js`, `LipSyncController.js`), the legacy backend files (`backend/main.py`, `routes/`, `services/`, `ai_engine/`, `config/`, `schemas/`, `requirements.txt`, `.gitignore`, `.env.example`) and `backend/alembic/versions/0001_initial.py` all have mtimes from 15:26 to 15:42, before the phase 04 window (17:59 to 18:17). Files with mtimes in that window match the report's "Files changed" list exactly (config.py, .env.app.example, requirements-app.txt, taxonomy.py, providers/fake_handlers.py, app/main.py, api/chat.py, api/feedback.py, services/chat/*, prompts/chat.py and rewrite.py, evals/*, scripts/usage_report.py, tests/unit and integration new files). The existing tests have mtimes before 16:36, so none was changed.
- Report completeness: ok. All 24 IDs (P04-E01 to P04-E24) have rows. `PY=` and `Approvals received:` lines are present. The eval summary lines, files changed and decisions sections are present.

## FAIL details for the implementer
- P04-E22: command `curl -s -X POST http://127.0.0.1:8000/v1/chat ... "How many coding videos did I watch?"` (pasted output, dev server with real Ollama tagging and fastembed) produced `"answer":"you watched 32 coding videos, ..."`; expected the answer to contain `39`. Phase 04 code cannot change this number. The count path is the same as the fixture run (which gives 39); the only variable is the category tags stored by phase 03. The card's expectation cannot be met with llama3.2:3b tags (phase 03 measured LLM-vs-fixture category agreement at 0.68). Do not change the code to force 39. Report it as a deviation or wait for the owner's decision on E22 (see For the owner).

## For the owner
- UNVERIFIED-LIVE items: none. E18 to E21 were re-run by me. E23 was judged from pasted, partly elided output plus the code and a passing test.
- UNVERIFIABLE items: none.
- To settle E22, pick one: (a) accept the 32 as a documented deviation, caused by the phase 03 tagger (agreement 0.68), in which case the phase has zero FAIL; (b) re-define E22 to use fixture tags (the eval harness already does this); or (c) start a dev session with a stronger tagging model and paste a SQL group-by of `videos.category` for that session next to the answer. I recommend (a) or (b). Either choice is yours, not the checker's.

- Judgment on the four deviations:
  1. `which one` as a follow-up start word: generic English and disclosed. Acceptable, though it was added so that golden case `night-channel-followup` passes. Low risk.
  2. `clean_query` also drops question words (what, which, do, watch, about, etc.): generic stopword removal applied to every query, not keyed to eval answers. Acceptable. Side effect: "watch" is removed from topic words (e.g. "Apple Watch"). Low risk.
  3. `expand_topic` (appends `. Topic: <label>` only when every query word is a category word): principled and matches the embedded-text format. Acceptable. Its effect on `workouts` is measured (0.497 to 0.646).
  4. Prompt tuning:
     - Deterministic `fact` sentence in `<stats>`: acceptable. Numbers still come from SQL.
     - Per-intent `INTENT_HINTS`: generic, acceptable.
     - Two rewrite examples: OVERFITTING. Example 2 in `app/prompts/rewrite.py` is the golden `yoga-followup` case verbatim ("Do I watch workout videos?" / "and what about yoga?" becomes "Do I watch yoga videos?"). Example 1 is nearly the golden `night-channel-followup` case. Those two golden cases are now answered by the prompt, so they no longer measure generalization. Replace both examples with non-golden ones (e.g. cooking / baking) and re-run E21 to see whether the two follow-up cases still pass. This is the most important finding.

- Other concerns (not FAILs):
  - P@5 is largely true by construction. The search applies the category filter taken from the question (`video_conditions`), and the ground truth for P@5 is the same fixture category. So `workouts` and `games` get P@5 = 1.00 whenever results exist. The hash embedder also reaches `retrieval_p_at_5_mean=1.00`. The number says little about embedding quality. Recommend a vector-only P@5 (no category filter) for these two cases.
  - The banned-word list includes `lazy`, `pathetic` and `loser`, which are exactly the words the golden `opinion-wasting` check requires to be absent. The guard then falls back to the template, so the check passes by design. These are generic insults, so the harm is small, but the list was tuned against the golden set.
  - `run_evals` returns exit 0 even when cases fail (`main` always returns 0). Do not use the exit code as a gate.
  - The output guard allows every number in `stats`, including numbers inside string facts (e.g. `22:00-4:59` gives 0 and 59), plus ±1 of each. Looser than intended, but within the card's wording.
  - The fake rewrite handler is hard-wired to golden text (`yoga`, `at night`). The card prescribes this (P04-T13), so it is not an implementer deviation, but the fake path does not test rewrite generalization.
  - Absence template joins with "and", not "or" as the card says. Cosmetic and undisclosed.
  - Calibration is in-sample (same six questions as the golden set). The tie rule is the implementer's own, disclosed. The default 0.40 stays, and the valid range is 0.38-0.55, so the data does not force a change.
  - Golden set: 25 cases; ids, intents and checks match the card table. No weakening found. Expected values come from `evals/ground_truth.py`, which recomputes them from the fixture in plain Python, not hard-coded. `test_tags.json` and existing tests are unchanged.
  - `backend/evals/reports/2026-12-13-llama3.2-3b.md` was not overwritten by me (mtime still 18:17). It is untracked and should be gitignored or committed, as the report says.
  - Port 8000 is down. The implementer's scratch zip (`C:/dev/alterego/tmp04`) and `E:/tmp/t04.zip` are gone. E: has about 443 MB free, above the 300 MB limit.

- Judgment on E22: the implementer's explanation is plausible and well supported. The dev path and the eval path differ only in tags: `build_context` says the job "gets the known ground truth" from the fixture tags, and the live server does not. The phase 03 report measured LLM-vs-fixture category agreement at 0.68 (43 of 63). 32 of 151 events (21%) is consistent with that, and the pasted "21%" matches the same total. The explanation is not proven, because no live category distribution was pasted. Grade: FAIL under the literal card (the answer must contain 39). It is not PASS-EVIDENCE, and calling it "partial" describes it accurately but does not change the grade. The owner decides (see above).
