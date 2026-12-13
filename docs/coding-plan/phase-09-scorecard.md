# Phase 09: Wrapped-style scorecard and downloadable PNG

## Goal

A "YouTube Wrapped" recap whose every number and the archetype are **computed in code** from the session's watch events (in the session's time zone). The LLM writes only short captions, which are validated and fall back to template lines. The user can download one PNG image of the final card. No share links, no public pages. Replaces the Autopsy feature (B-25, B-26, LLM-invented scores).

## Prerequisites

- Phase 08 checker verdict has zero FAIL.
- Optional: `APPROVED: G-DL-FONT` for the bundled Inter font.

## Safety rules for this phase

S1-S11. The PNG and the caption prompt never contain video titles, video IDs, timestamps, the time zone, channel names, suspicious titles, sensitive categories (`self_help_mental_health`, `news_politics`) or the moods `anxious`/`dark`. The private Wrapped page may show the most-rewatched title (it is the user's own data, shown only to them).

## Dependencies

Backend add: `pillow` (pin). Frontend: none (`framer-motion` already installed, decision D11). Remove: none.

## Model needed

Tests: `FakeLLM` caption handler. LIVE: Ollama for real captions.

---

## Task cards

### P09-T01 Metrics: `backend/app/services/scorecard/metrics.py`

One SQL query loads the session's events joined to videos (`watched_at`, `video_pk`, `category`, `mood`, `channel`, `source`, `is_short`, `title`, `watch_count`, `suspicious`); a **pure** function computes everything:

```python
@dataclass(frozen=True)
class EventRow: watched_at: datetime; video_pk: int | None; category: str | None; mood: str | None
                channel: str | None; source: str | None; is_short: bool; title: str | None
                watch_count: int | None; suspicious: bool

def compute_metrics(rows: list[EventRow], tz: str) -> dict
```

| Key | Definition |
|---|---|
| `events` | number of events |
| `unique_videos`, `unique_channels` | distinct non-null `video_pk` / channel |
| `span_days`, `active_days`, `per_active_day` | local-date range length (inclusive), distinct local dates, `events / active_days` rounded to 1 decimal |
| `top_categories` | top 5 `{key, label, share, sensitive}` excluding `other` |
| `top_channels` | top 5 `{name, events}` |
| `night_share` | share of events with local hour in 22..23 or 0..4 |
| `peak_hour`, `peak_weekday`, `hour_histogram` | modes and a 24-length list |
| `longest_binge` | most events in a run where consecutive gaps are **<= 20 minutes** |
| `binge_sessions` | number of runs with at least 5 events |
| `longest_streak_days` | most consecutive local dates with at least one event |
| `rewatch_ratio` | `1 - unique_videos / events_with_video` |
| `most_rewatched` | `{title, watch_count}` of the highest `watch_count` non-suspicious video (private) |
| `loyalty` | share of events from the top 5 channels |
| `diversity` | normalised Shannon entropy of category shares: `-sum(p ln p) / ln(18)` (0..1) |
| `mood_mix` | `[{key, share}]` |
| `music_share`, `shorts_share` | shares of events with `source == "yt_music"` / `is_short` |

### P09-T02 Archetypes: `backend/app/services/scorecard/archetypes.py`

Each rule returns a strength (value / threshold; "or" rules take the max, "and" rules the min). Qualifies at strength >= 1. Primary = highest; trait = second highest qualifying; none -> `balanced_browser` "The Balanced Browser".

| key | name | strength |
|---|---|---|
| `night_owl` | The Night Owl | `night_share / 0.30` |
| `binge_diver` | The Binge Diver | `max(longest_binge / 15, (binge_sessions / active_days) / 0.5)` |
| `loyalist` | The Loyalist | `loyalty / 0.50` |
| `explorer` | The Explorer | `min(diversity / 0.80, (unique_channels / unique_videos) / 0.60)` |
| `self_improver` | The Self-Improver | `share(programming + science_education + self_help_mental_health + fitness_health + finance_business) / 0.45` |
| `soundtracker` | The Soundtrack Liver | `music_share / 0.35` |
| `newshound` | The Newshound | `max(share(news_politics) / 0.20, share(mood outrage) / 0.15)` |
| `comfort_rewatcher` | The Comfort Rewatcher | `rewatch_ratio / 0.25` |
| `scroller` | The Shorts Scroller | `shorts_share / 0.40` |

Each archetype has a fixed `tagline` template (e.g. `night_owl`: "Your best ideas arrive after midnight. So do your videos."). On the fixture (UTC, fixture tags) the result must be primary `comfort_rewatcher` (rewatch ratio 1 - 65/150 = 0.567) with trait `self_improver` (share at least 89/151 = 0.589).

### P09-T03 Slides and captions: `backend/app/services/scorecard/captions.py`, `backend/app/prompts/captions.py`

- Slide keys in order: `intro`, `top_categories`, `night_owl`, `binge`, `streak`, `loyalty_or_explorer`, `mood_mix`, `rewatch`, `archetype`.
- Every slide has a deterministic template line, e.g. `intro`: "{events} videos opened in {span_days} days.", `night_owl`: "{night_pct}% of your watching happens after 10 pm.", `rewatch`: "You came back to one video {watch_count} times." (the title appears in the slide data, never in the line).
- Caption prompt (architecture prompt 5, local): playful one-liners, use only numbers in `<metrics>`, max 14 words per line, no emojis, never mention health, diagnoses, body image, sexuality, religion or politics. `<metrics>` = a **caption-safe** copy: no titles, no channel names, no sensitive categories, no `anxious`/`dark` moods. JSON `{"headline": str, "lines": {"<slide_key>": str}}`.
- `generate_json(..., temperature=0.9, check=caption_check)`; `caption_check` rejects: missing/extra slide keys, any line or headline over 14 words, any number not in the allowed set (integers in the safe metrics, `round(100*share)` for shares, and ±1), banned words (`depress`, `anxi`, `therapy`, `suicid`, `politic`, `religio`, `sex`, `weight`, `diet`, plus the sensitive category labels). Per-line fallback: a line that fails is replaced by its template line; if the whole call fails, all template lines and `captions_source = "template"`.
- Cache: store `{"metrics", "archetype", "slides", "headline", "captions_source", "job_id"}` in `profiles.scorecard`; reuse while `job_id` matches (no LLM call on repeat views).

### P09-T04 PNG renderer: `backend/app/services/scorecard/render_png.py`

- `sanitize_payload(scorecard) -> dict` (allowlist only): archetype `name`, `tagline`, trait name; `events_rounded` (nearest 10); `span_days`; up to 3 non-sensitive top category labels with whole-number percentages; `night_pct`; `peak_hour`; `longest_streak_days`; `longest_binge`; up to 3 moods excluding `anxious`/`dark`; the headline only if `captions_source == "llm"` and it passed `caption_check`, else the template headline "Your year in videos".
- `render_card(payload) -> bytes`: Pillow, 1080x1350 RGB, a bold gradient background, archetype name large, tagline, 4-5 stat rows, footer "Alter-ego, made locally". Font: `backend/app/assets/fonts/Inter-*.ttf` if present (G-DL-FONT, OFL licence file committed next to it), else `ImageFont.load_default(size=...)`. No network access.

### P09-T05 Routes: `backend/app/api/scorecard.py`

- `GET /v1/scorecard` -> 409 `NOT_READY` unless the latest job is ready; else `{"archetype": {"key", "name", "tagline", "trait": {"key", "name"} | null}, "metrics": {...}, "slides": [{"key", "data", "line"}], "headline", "captions_source"}`.
- `GET /v1/scorecard.png` -> `image/png` with `Content-Disposition: attachment; filename="alterego-wrapped.png"` and `Cache-Control: private, no-store`.
- FakeLLM `captions` handler (in `fake_handlers.py`): returns the template lines and headline "Wrapped, made locally" (valid under `caption_check`).

### P09-T06 Frontend: `frontend/src/pages/WrappedPage.jsx`

- Route `/wrapped` (lazy, same `ready` guard as `/chat`); a "See my Wrapped" link in the chat page header and on the processing-complete state.
- Slides from `GET /v1/scorecard`, one per screen with `framer-motion` transitions (disabled when `prefers-reduced-motion`), keyboard arrows and buttons with `aria-label`s; `rewatch` slide shows the title privately; final `archetype` card has a **Download image** button: `requestBinary("GET", "/v1/scorecard.png")` -> `Blob` -> object URL -> temporary `<a download="alterego-wrapped.png">` -> revoke the URL.
- Endpoint helpers `getScorecard()` and `downloadScorecardPng()` in `endpoints.js`.

### P09-T07 Tests

Backend unit: `test_metrics.py` (`test_binge_gap_20_min_continues_21_breaks`, `test_streak_across_local_midnight`, `test_night_share_in_timezone`, `test_rewatch_ratio`, `test_diversity_bounds`, `test_loyalty_top5`), `test_archetypes.py` (one synthetic metric set per rule -> that key; `test_default_balanced_browser`; `test_trait_is_second`), `test_captions.py` (`test_valid_llm_captions`, `test_long_line_replaced_by_template`, `test_unknown_number_rejected`, `test_sensitive_word_rejected`, `test_llm_down_all_template`), `test_png.py` (`test_sanitize_payload_allowlist` (no `title`, `video_id`, `channel`, sensitive labels, `anxious`, `dark` anywhere in `json.dumps(payload)`), `test_events_rounded_to_10`, `test_render_png_header_and_size` (bytes start with `\x89PNG`; size 1080x1350)).

Backend integration (marked `db`): `test_scorecard.py`: `test_scorecard_not_ready_409`, `test_fixture_archetype` (primary `comfort_rewatcher`, trait `self_improver`), `test_fixture_metrics` (`events == 151`, `unique_videos == 65`, `most_rewatched.watch_count == 7`, `round(night_share, 2) == 0.32`), `test_png_route_attachment` (200, `image/png`, `attachment` in Content-Disposition), `test_png_payload_has_no_session_titles` (the sanitized payload contains none of the session's 65 titles and neither injection substring), `test_captions_cached_no_second_llm_call`.

Frontend (Vitest): `src/pages/WrappedPage.test.jsx` (`renders slides from scorecard`, `download button requests the png and creates an object URL`).

### P09-T08 LIVE

Dev server with Ollama: `curl -s http://127.0.0.1:8000/v1/scorecard -H "X-Session-Id: <ready id>"` (paste archetype, headline, `captions_source`); `curl -s -o w.png -H "X-Session-Id: <id>" http://127.0.0.1:8000/v1/scorecard.png` then `"$PY" -I -c "from PIL import Image; im=Image.open('w.png'); print(im.format, im.size)"`; open the PNG and describe it in the report; delete `w.png`.

### P09-T09 Report

## Delete list

None (Autopsy files were deleted in phase 05).

## Do not touch

`backend/app/services/chat/*`, avatar module, migration `0001_initial.py`.

---

## Expected Outcome

| ID | Label | Check | Expected |
|---|---|---|---|
| P09-E01 | STATIC | `grep -c "def compute_metrics" backend/app/services/scorecard/metrics.py` | `1` |
| P09-E02 | STATIC | `grep -c "night_owl\|binge_diver\|loyalist\|explorer\|self_improver\|soundtracker\|newshound\|comfort_rewatcher\|scroller\|balanced_browser" backend/app/services/scorecard/archetypes.py` | `10` or more. |
| P09-E03 | STATIC | `grep -rniE "narciss|deception|drift_score|bias" backend/app/services/scorecard frontend/src/pages/WrappedPage.jsx` | No output. |
| P09-E04 | STATIC | Global G-16, G-17 | No output. |
| P09-E05 | STATIC | `grep -n "attachment; filename=\"alterego-wrapped.png\"" backend/app/api/scorecard.py` | One line. |
| P09-E06 | STATIC | `grep -rn "requests\.\|httpx\.\|urlopen" backend/app/services/scorecard` | No output (renderer is offline). |
| P09-E07 | STATIC | `grep -n "prefers-reduced-motion\|useReducedMotion" frontend/src/pages/WrappedPage.jsx` | One or more lines. |
| P09-E08 | TEST | `cd backend && "$PY" -m pytest -q tests/unit/test_metrics.py tests/unit/test_archetypes.py tests/unit/test_captions.py tests/unit/test_png.py` | Exit 0. |
| P09-E09 | TEST | `cd backend && "$PY" -m pytest -q tests/integration/test_scorecard.py` | `6 passed`. |
| P09-E10 | TEST | `cd backend && "$PY" -m pytest -q` | Exit 0. |
| P09-E11 | TEST | `cd backend && "$PY" -m ruff check app tests evals scripts` | Exit 0. |
| P09-E12 | TEST | `cd frontend && npm run lint && npm run test && npm run build` | Exit 0; `WrappedPage.test.jsx` passed. |
| P09-E13 | LIVE | P09-T08 scorecard curl | JSON with `"key":"comfort_rewatcher"` as primary archetype; `captions_source` pasted. |
| P09-E14 | LIVE | P09-T08 PNG check | Prints `PNG (1080, 1350)`. |
| P09-E15 | LIVE | Browser check (if available) | Written observations: slides advance, reduced-motion respected, download produces `alterego-wrapped.png`. |

---

## Phase Report Template

Copy to `docs/coding-plan/reports/phase-09-report.md`:

```markdown
# Phase 09 report
PY=<interpreter path used>
Approvals received: <G-DL-FONT yes/no>

| ID | Status (done/partial/not done/deviated/deferred (gate not approved)) | Evidence (command + actual output, or file:line) | Deviation notes |
|---|---|---|---|
| P09-E01 | | | |
| P09-E02 | | | |
| P09-E03 | | | |
| P09-E04 | | | |
| P09-E05 | | | |
| P09-E06 | | | |
| P09-E07 | | | |
| P09-E08 | | | |
| P09-E09 | | | |
| P09-E10 | | | |
| P09-E11 | | | |
| P09-E12 | | | |
| P09-E13 | | | |
| P09-E14 | | | |
| P09-E15 | | | |

## Files changed (created / modified / deleted)
## Decisions made during the phase
## Blockers / questions for the owner
```
