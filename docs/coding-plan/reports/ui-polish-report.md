# UI polish report

Branch `rebuild/local-first-rag`, all changes left uncommitted. No new dependencies. VRM file, `.env*`, alembic and `docs/` (other than this report) untouched.

Direction used (unslop): product is a local, private "YouTube twin"; character calm, playful, a little warm; neutrals are one blue-grey ramp (#0b0d14 page, #11141c card), one amber accent, the avatar and the Wrapped slides carry the colour. Removed the indigo/pink/cyan theme, body radial washes and glow shadows. Sentence case, no tracked uppercase, no emoji, no gradient text.

## 1. Chat sentence (backend) - DONE

- `backend/app/services/chat/templates.py`: new `count_phrase()` (noun phrase from the filters: category, mood, channel, late-night hours, weekdays, date range, topic) and `hour_label()` (12-hour clock). `_join` now uses an Oxford comma when an item already contains "and".
  - count: "You watched 32 programming and software videos, about 21% of your 151 watches."
  - top: "Your top channels are A with 9 watches, B with 8 and C with 7."
  - time: "You watch most around 7 am, and 32% ..." (was "7:00").
  - compare: adds the shares when known: "Lately gaming went up (from 10% to 18% of your watching) and music went down (from 20% to 12% of your watching)."
  - absence/summary: "sports, travel, and beauty and fashion" (no more "and ... and").
- `backend/app/services/chat/orchestrator.py`: `stats_count` now carries `phrase`, `topic` and a natural `fact` ("The user watched 32 programming ... which is 21% of their 151 total watches"); `stats_time` carries `peak_label`.
- `backend/app/prompts/chat.py`: intent hints for `stats_count` and `stats_time` give the model the exact sentence shape (this was the source of "21% of 32 videos, which is 32 videos": the old fact said "32 of 151 watch events (21%) match" and the 3B model garbled it).
- Tests: `tests/unit/test_templates.py` and `tests/integration/test_chat.py`. Existing expected strings had to change because the sentences themselves changed (6 expected strings: count, top, time, absence, summary, and the LLM-down integration answer); nothing was removed or skipped. Added 5 new tests (natural count sentence with filters/singular/phrase, number not repeated, top names dimension and counts, 12-hour clock, compare with shares).
- Evidence: after restarting the backend, the live question "How many programming and software videos did I watch?" answered "You watched 32 programming and software videos, about 21% of your 151 watches." (real Ollama model, screenshot at 1280, 768 and 360 px). Fake-LLM golden evals: `cases=25 passed=25 failed=0`, intent_accuracy 1.00.
- I stopped the orchestrator's uvicorn (PID 23284) and started a fresh one on 127.0.0.1:8000 (now PID 33432, left running).

## 2. Wrapped slides - DONE

`frontend/src/pages/WrappedPage.jsx` (rewritten). Full-bleed `100dvh` slides; one deep tone per slide with a light tint of the same hue for the figure (indigo, teal, violet, ember, gold, green, magenta, blue, rose); huge figure (up to 18rem, steps down for long names so nothing overflows); small sentence-case kicker; the caption line; ranked thin bars (scaleX transform, not width) for topics and moods; progress segments along the top (`role=progressbar`, aria-valuenow/valuetext); tap zones (left third back, right two thirds next, with chevrons on hover/focus at md+); ArrowLeft/ArrowRight; horizontal swipe on touch/pen (>=48 px, mostly horizontal); direction-aware enter/exit transition (opacity + 32-48 px slide, 0.38 s, one easing curve); `useReducedMotion` removes the movement (and the global CSS block removes transitions); header with the headline, "n / total" and a visible "Back to chat" link with an X icon; last slide has "Download image" (aria-label unchanged) in an off-white button. Back/Next button row removed; the `Previous slide` / `Next slide` aria-labels now live on the tap zones (disabled at the ends).
- Tests (`WrappedPage.test.jsx`): the two existing tests unchanged and passing; 5 added (progress bar value and segments, tap zones and disabled ends, swipe, vertical drag ignored, back-to-chat link).
- Evidence: 1280 px, 360 px screenshots of slides 1, 2, 7, 8, 9; click on the right side advanced (2/9); ArrowRight x7 reached slide 8; no horizontal scroll (scrollWidth == innerWidth) at 360, no control under 44 px.

## 3. Chat layout - DONE

`ChatPage.jsx`, `components/chat/{MessageBubble,MessageList,Composer,SuggestedQuestions,CitationsDrawer,FeedbackButtons,GroundingChip,MicButton}.jsx`.
- Two-column layout from `lg` (1024); stacked (avatar strip on top, 26dvh) below that so tablets and phones get a full-width readable chat. Chat column fills the rest, messages and composer in a centred `max-w-3xl` column.
- "Speak replies" is a labelled switch (`role=switch`, visible focus ring) in the header next to "See my Wrapped" and the menu (now an icon button). Turning it off stops playback.
- Suggested questions: five chips before the first message (wrapped, as before); after it, one horizontally scrollable row above the input, hiding questions already asked. Chips are 44 px tall.
- Bubbles: user on a raised surface, twin on a card with hairline; actions row inside the twin bubble (play, grounding as a small dot plus text, "Show sources (n)" with chevron that opens a bordered list, thumbs up/down with a pressed state and "Thanks"). Icon hit areas are 44 px with negative margins so the bubble stays compact. Composer is one rounded field with mic inside and an amber send button.
- Tests: `ChatPage.test.jsx` unchanged and passing (five `rounded-full` chips); new `ChatPage.suggestions.test.jsx` (chips remain after first message, asked one hidden, switch toggles and stops audio).
- Evidence: screenshots at 1280, 768, 360; keyboard Tab shows a 2 px amber ring on the link and on the switch track (computed box-shadow checked).

## 4. Avatar - DONE

- Framing (config only): `avatar.config.js` `face` pos [0,1.34,1.5] target [0,1.34,0] for the 4:5 desktop panel (hat to mid-chest), plus `wide` for short wide strips (pos [0,1.45,1.1]); `pickFraming(config, aspect)` chooses by canvas aspect in `AvatarStage.jsx` (`CameraRig`).
- Idle motion: new `avatar/idle.js` (pure `idlePose(t, still)`: ~4 s breathing on spine/chest, head sway y 0.05, x 0.015, z 0.02 rad) applied in `AvatarModel.jsx` before `vrm.update`; upper arms are lowered from the T-pose (1.15 rad). `prefers-reduced-motion` gives a fixed pose. `LipSyncDriver.jsx` untouched.
- Panel: a rounded card on the page ramp (`bg-card`) with the persona catchphrase under it on lg; the avatar is the only saturated element on the screen. `AvatarPoster` lost its border to avoid a double frame.
- Tests: `idle.test.js` (still when reduced, small bounded angles that actually move, arm rest range), `avatar.config.test.js` (framing selection, head-height targets).
- Evidence: screenshots at 1280 (face, shoulders, arms down), 768 and 360 (wide framing, head centred). Note: in the Browser pane's size emulation the WebGL layer is not captured by screenshots; I verified the canvas pixels by copying the canvas into a temporary overlay image (removed on reload).

## 5. Landing and processing - DONE

- `LandingPage.jsx`: two columns from lg (headline, subhead, drop zone, "How to get your Takeout", privacy line with a lock icon; right: an "Example conversation" card and two short value bullets). Headline is plain, no gradient or purple span. Privacy line kept verbatim. Drop zone keeps its aria-label and keyboard behaviour. The example answer is labelled as an example.
- `ProcessingPage.jsx`: friendlier step copy ("Reading your titles", "Making them searchable", "Getting to know you" with one-line hints), a stepper with check/current/upcoming marks (sr-only "Done/Now/Next"), "Everything happens on this computer. It usually takes a minute or two.", amber progress bar via transform. Failure and empty states restyled with 44 px buttons.
- `NotFoundPage.jsx`: heading weight only.
- Existing Landing/Processing tests pass unchanged.
- Evidence: landing at 1280, 768 (stacked), 360; processing seen at 1280 and 360 after a re-upload (the fixture analysis finishes in about a second, so the page was captured at "Reading your titles").

## 6. Responsive check - DONE

Viewport set with `resize_window` to 360x740, 768x1024 and 1280x800, reset to the desktop preset at the end. For each of landing, processing (360, 1280), chat, wrapped:
- `document.documentElement.scrollWidth == innerWidth` at 360, 768 and 1280 (landing, chat, wrapped checked by script); no horizontal scroll.
- Interactive elements under 44 px: none on landing/wrapped/chat at 360; the only item is the hidden file input (1x1) and the collapsed skip link (expands on focus).
- Focus visible on links, buttons and the switch (computed ring checked in the browser).
- Bugs found and fixed during the check: header overflow at 768 (layout switch moved from md to lg), a `sr-only`/`mr-auto` conflict, 31 px wide progress buttons (progress is now a non-interactive bar), white scrollbar on the chip row (hidden, `color-scheme: dark`), placeholder wrapping at 360 (shorter text "Ask your twin anything...").

## Final results

- `cd frontend && npm run lint`: 0 warnings. `npm run test`: 15 files, 46 tests passed (new tests added in WrappedPage, ChatPage.suggestions, idle and avatar.config; none removed). `npm run build`: ok (existing large-chunk notice only).
- `cd backend && python -m pytest -q`: 360 passed. `ruff check app tests evals scripts`: all checks passed. `python -m evals.run_evals --llm fake --embedder hash`: 25/25 passed, intent_accuracy 1.00.
- Global greps G-01 to G-18 (with `$X`): all print nothing.
- Cleanup: test session deleted through "Delete my data" (app returned to `/`); temporary CORS server on 8765 stopped; frontend dev server and Docker DB untouched; backend left running on 8000 (new PID).

## Deviations and not done

- The existing expected strings in 6 backend assertions were updated to the new wording (see 1); no test was weakened, skipped or deleted.
- Progress segments are not clickable (touch target rule); navigation is tap, keys and swipe.
- Swipe was covered by unit tests (pointer events) and not by a real touch device; the Browser pane emulates touch only as mouse clicks.
- The reduced-motion paths were verified by code and the global CSS block, not by toggling the OS setting in the pane.
- Legacy `components/ChatWindow.jsx` (unused) was left alone.
- The Wrapped slide text and scorecard PNG are unchanged.

## Files changed

Backend: `backend/app/prompts/chat.py`, `backend/app/services/chat/orchestrator.py`, `backend/app/services/chat/templates.py`, `backend/tests/unit/test_templates.py`, `backend/tests/integration/test_chat.py`.

Frontend: `src/index.css`, `src/pages/{WrappedPage,ChatPage,LandingPage,ProcessingPage,NotFoundPage}.jsx`, `src/pages/WrappedPage.test.jsx`, `src/pages/ChatPage.suggestions.test.jsx` (new), `src/components/chat/{CitationsDrawer,Composer,FeedbackButtons,GroundingChip,MessageBubble,MessageList,MicButton,SuggestedQuestions}.jsx`, `src/avatar/{AvatarModel,AvatarPoster,AvatarStage}.jsx`, `src/avatar/avatar.config.js`, `src/avatar/avatar.config.test.js`, `src/avatar/idle.js` (new), `src/avatar/idle.test.js` (new).

Report: `docs/coding-plan/reports/ui-polish-report.md`.
