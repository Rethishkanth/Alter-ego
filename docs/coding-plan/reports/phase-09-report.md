# Phase 09 report
PY=C:/dev/alterego/venv/Scripts/python.exe
Approvals received: G-DL-FONT no (Pillow default font used; no font downloaded)

| ID | Status | Evidence | Deviation notes |
|---|---|---|---|
| P09-E01 | done | `grep -c "def compute_metrics" backend/app/services/scorecard/metrics.py` -> `1` | |
| P09-E02 | done | grep -c on archetypes.py -> `20` (>= 10) | |
| P09-E03 | done | `grep -rniE "narciss\|deception\|drift_score\|bias" backend/app/services/scorecard frontend/src/pages/WrappedPage.jsx` -> no output | |
| P09-E04 | done | G-16 and G-17 greps -> no output | |
| P09-E05 | done | `backend/app/api/scorecard.py:62: "Content-Disposition": 'attachment; filename="alterego-wrapped.png"',` | |
| P09-E06 | done | `grep -rn "requests\.\|httpx\.\|urlopen" backend/app/services/scorecard` -> no output | |
| P09-E07 | done | `WrappedPage.jsx:2` import and `:49 const reduceMotion = useReducedMotion();` | |
| P09-E08 | done | `pytest -q tests/unit/test_metrics.py tests/unit/test_archetypes.py tests/unit/test_captions.py tests/unit/test_png.py` -> `32 passed in 1.15s` | |
| P09-E09 | done | `pytest -q tests/integration/test_scorecard.py` -> `6 passed in 4.18s` | |
| P09-E10 | done | `pytest -q` -> `355 passed in 45.38s` | |
| P09-E11 | done | `ruff check app tests evals scripts` -> `All checks passed!` | |
| P09-E12 | done | lint exit 0; vitest `Test Files 10 passed (10)`, `Tests 27 passed (27)` incl. `WrappedPage.test.jsx (2 tests)`; `vite build` -> `built in 6.48s` | |
| P09-E13 | done | Live app on 127.0.0.1:8000 (Docker DB 5433, real Ollama llama3.2:3b, `AE_EMBEDDER=hash`, STT/TTS off), fixture uploaded, `GET /v1/scorecard` (2.9 s): archetype `{"key": "comfort_rewatcher", ... "trait": {"key": "self_improver", ...}}`, `headline` "Your YouTube Rewind", `captions_source` `llm`. Metrics: events 151, unique_videos 65, night_share 0.3245, rewatch_ratio 0.5667, longest_binge 3, binge_sessions 0, streak 16. | Tags here came from the real LLM (hash embedder), yet result matched fixture expectation. |
| P09-E14 | done | `-o w.png` then `"$PY" -I -c "from PIL import Image..."` -> `PNG (1080, 1350)`; headers: `content-disposition: attachment; filename="alterego-wrapped.png"`, `cache-control: private, no-store`, `content-type: image/png`. Image viewed: purple-to-orange gradient, headline top-left, "The Comfort Rewatcher" large, tagline, "Also: The Self-Improver", five black rounded stat rows (150 videos in 91 days; top topics; 32% after 10 pm, peak hour 07:00; longest binge/streak; vibes), footer "Alter-ego, made locally". First render had the footer overlapping the last row; layout fixed and re-rendered, no overlap. `w.png` deleted. | Default Pillow font (gate not approved). |
| P09-E15 | partial | Vite dev server + built-in Browser, session set in localStorage, `/wrapped`: slides rendered and advanced with ArrowRight (intro "151 \| 151 videos opened in 91 days." -> binge -> loyalty_or_explorer ... reached last slide where "Download image" exists); clicking it called an anchor with `download="alterego-wrapped.png"` and a `blob:` href. Reduced-motion not toggled in the browser (media query was false; emulation unavailable); behaviour relies on `useReducedMotion` (framer-motion) and is only code-verified. Tab polling was throttled so some slides repeated in my sampling. | Reduced-motion not verified live. |

Global greps G-01..G-17 (all with From <= 09) run with `$X`: no output for any (G-13, G-14 also empty; legacy already deleted).

## Files changed (created / modified / deleted)
Created: backend/app/services/scorecard/{__init__,metrics,archetypes,captions,render_png}.py, backend/app/prompts/captions.py, backend/app/api/scorecard.py, backend/tests/unit/{test_metrics,test_archetypes,test_captions,test_png}.py, backend/tests/integration/test_scorecard.py, frontend/src/pages/WrappedPage.jsx, frontend/src/pages/WrappedPage.test.jsx.
Modified: backend/app/main.py (router), backend/app/providers/fake_handlers.py (captions handler), backend/requirements.txt (`pillow==13.0.0`, already installed in $PY), frontend/src/api/endpoints.js (getScorecard, downloadScorecardPng), frontend/src/App.jsx (`/wrapped` lazy route; ChatGuard generalised to ReadyGuard), frontend/src/pages/ChatPage.jsx ("See my Wrapped" link).
Deleted: none. Temporary live files deleted; the live test session was deleted via `DELETE /v1/sessions/me` (204); servers I started (uvicorn, vite) were stopped.

## Decisions made during the phase
- Metrics add a `category_mix` key (full category shares) because archetype rules need shares of categories beyond the top 5.
- Caption prompt includes a `<slides>` block of template lines; FakeLLM handler echoes them (valid under `caption_check`).
- `caption_check(captions, allowed)` takes the allowed-number set; allowed = numbers in the caption-safe metrics, integers +-1, and the constant 10 (template says "10 pm").
- Per-line fallback: if retries are exhausted but the last output has all slide keys, failing lines are replaced by template lines (source stays `llm` if any line or headline was usable); otherwise all template.
- Scorecard cached in `profiles.scorecard` keyed by `job_id`; PNG route reuses the cache.
- Archetype tagline for explorer avoids the word "channel" (payload test forbids it).
- PNG payload keys avoid the substrings `title` and `channel`.
- Moods `anxious`/`dark` and sensitive categories are also hidden from slide data on the Wrapped page.
- Ruff B905: `zip(..., strict=True)`.

## Blockers / questions for the owner
- G-DL-FONT not approved: Inter font not bundled; the card uses Pillow's default font.
- "See my Wrapped" link on the processing-complete state not added: ProcessingPage redirects to /chat immediately on ready, so there is no visible complete state; the link is in the chat header only.
- Reduced-motion behaviour and a real download in a browser (file saved) were not verified live.
