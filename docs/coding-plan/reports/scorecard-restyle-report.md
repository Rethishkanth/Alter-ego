# Scorecard restyle report

Status: done. Nothing committed or staged.

## Files
- `backend/app/services/scorecard/render_png.py`: renderer rewritten (payload sanitising unchanged except one added key `events`).
- `backend/app/assets/fonts/Anton-Regular.ttf`, `OFL.txt`: copied from `frontend/public/fonts/` (already-approved asset, no download).
- `backend/tests/unit/test_png.py`: new tests added; existing ones untouched.
- Live-check scripts and images are outside the repo in `C:/dev/alterego/live/`.

## Direction
Flat page #EDEDEC, ink #0A0A0A, greys #404040 / #606060 for secondary and muted text (contrast above 4.5:1), hairline rules, no gradient, no pills, no colour. Header "Your year in videos" in muted grey over an ink rule. The archetype name is the hero in Anton, uppercase, auto-fitted (largest size from 460 down so at most 3 lines fit the width and the available height; tight leading about 1.12 of cap height). Under it: caption (38 px sans, max 3 lines, ellipsis only as last resort), "Also: <trait>" in muted text (omitted when there is none). Stats block is anchored above the footer: 2x2 grid with big Anton figures and small labels (151 watches over 91 days; 32% of watching after 10 pm, peak hour 07:00; 3 videos in your longest binge; 16 days in your longest streak), then quiet lines "Top topics: ..." and "Vibes: ...". Footer: "Alter-ego, made locally" left, "— your twin" right (the em dash is drawn as a rule because Pillow's built-in font has no such glyph). Body font: Pillow's built-in vector sans (`ImageFont.load_default(size)`, since no Inter/other sans exists in the repo); the code uses `Inter-*.ttf` automatically if one is ever added. Everything except the Anton text is sentence case.

## 150 vs 151
The card printed `events_rounded` (nearest 10, a deliberate phase-09 privacy rounding of `metrics.events`) with the label "videos". `metrics.events` is the count of watch events kept after cleaning (151 for the fixture; unique videos are 65), the same figure the profile and the Wrapped first slide show ("Videos watched"). The rounding had no real privacy benefit and made the card disagree with the app, so the card now prints the exact `events` figure (thousands separator) labelled "watches over N days". `events_rounded` is still produced in the payload and its test still passes; backend metrics are unchanged.

## Tests
`pytest -q`: 1811 passed. `ruff check app tests evals scripts`: all checks passed. Global greps G-01..G-18 (with `$X`): no output. New tests: flat grey corners and left-margin samples (top/middle/bottom identical), all pixels monochrome with ink present, exact events and stat labels from metrics, very long archetype name stays inside margins with margins untouched, one category / no trait / no moods / no peak hour, empty data, sensitive categories absent.

## Live check
Restarted uvicorn (fresh process, port 8000, log `C:/dev/alterego/live/uvicorn-scorecard.log`, left running). Created a session, uploaded `test_data/Takeout.zip`, job ready, `GET /v1/scorecard.png` returned 200 `image/png`; saved `C:/dev/alterego/live/scorecard-new.png`; session deleted (204).
- `scorecard-new.png` (note: the live session's headline was the LLM/template text "Your YouTube Rewind"): light grey page, giant two-line black "THE COMFORT / REWATCHER" filling the width, calm grey caption, "Also: The Self-Improver", ink rule then 2x2 figures with hairlines, topics and vibes lines, footer with dash and credit. No clipping or overlap; a modest empty band (about 60 px) between the trait and the stats rule.
- `card-long.png` (very long archetype, 6x repeated caption, long trait): three-line Anton at a smaller size, caption cut with an ellipsis on line 3, trait on one line; a larger empty band above the stats (about 180 px) but nothing clipped.
- `card-short.png` ("The Loyalist", no trait, one topic, no moods, no peak hour): two huge lines, quiet single topics line, no vibes line, no peak hour; well balanced.
First render had a missing em dash glyph (tofu box) and a truncated peak-hour label; both fixed in round one (two rounds total).

## Deviations / not done
- Body font is Pillow's bundled sans, not Inter (not in the repo, no downloads allowed).
- Empty band above the stats on cards with a long archetype/short content is accepted rather than vertically redistributed.
- Frontend untouched (no PNG preview depends on the size).
