# Editorial redesign report (resumed run)

Design guide: `.claude/skills/unslop` (Damir Sokolovsky, CC BY 4.0), used as a guide only. No backend files touched, nothing committed or staged.

## Direction
- Product: a private, local app that turns your YouTube watch history into a chat with a talking twin.
- Character: bold, editorial, deadpan.
- World: a gallery wall / printed magazine; the history as pinned cards.
- Moments: (1) landing hero, a giant "YOUR YOUTUBE TWIN" over a curved 3D carousel of greyscale cards; (2) Wrapped slides as full-bleed poster pages with giant Anton figures.
- Signature: a small "— your twin" credit at the foot of each card and Wrapped slide, used nowhere else.

Palette: light grey page (#EDEDED), ink #0A0A0A, grey steps, no hue in the chrome; avatar blue/VRM is the only colour; signal red-orange (#C2330F, 4.7:1) reserved for live states. Type: Anton (self-hosted `@font-face`, `font-display: swap`) for display; existing system sans for body, weights 400/500, tabular numerals.

## Audit (state found on resume, from git diff and screenshots)
1. Previous agent had already restyled all screens (CSS tokens, Anton, Carousel3D, LandingCards, Credit, SkipLink, Wrapped posters, chat, processing, 404).
2. BUG: `tailwind.config.js` had no `card` or `popover` colours, so `bg-card`, `bg-popover`, `text-card-foreground` (12+ uses: drop zone, cards, bubbles, switch, menu) generated no CSS. Fixed.
3. No tests for the carousel (missing). Added.
4. Dev server on :3000 serves a stale Tailwind config (it predates the config edits: no `text-avatar`, so the avatar bust rendered black). A production build has the rules; verified live through a second dev server (below).
5. 404 link: previously 24 px at 360 px; now 152x44.
6. Remaining slop signs checked and absent: emoji, gradients, glows, pulse, transition-all, uppercase tracked labels, exclamation marks.

## Per-pass log
1. Spacing: 4 px grid, page padding 24/32/48, 44 px targets (measured, below).
2. Color: one neutral ramp in CSS variables, three text roles, black primary buttons, one tiny signal accent; the card/popover token fix lands here.
3. Icons: lucide only, 16-24 px at 1.5 stroke, no emoji.
4. Copy: sentence case, no exclamation marks, short labels; display face is the only uppercase.
5. Type: Anton display with `clamp()`/vw sizes, line height 0.9; body 400/500.
6. Layout: full-width hero headline, 5/7 split for intro and drop zone, carousel under it; Wrapped poster layout; chat avatar stage left on desktop, stacked on mobile.
7. Details: 4-12 px radii, hairlines, black 2 px focus rings with offset (white on dark slides), skip links on every page.
8. Visuals: carousel cards from real product content (example Q and A, Wrapped "32%", avatar in colour, Takeout steps, privacy).
9. Motion: slow 6 s carousel rotation, paused on hover, focus and with a pause button, off under reduced motion; no loops elsewhere; named transitions only; one ease curve.

## Checklist
- [x] Direction written; [x] 4 px scale; [x] aligned columns; [x] one neutral ramp, one accent with contrast; [x] no hue gradients/glows (the only shadow is a soft neutral 10% on cards and the menu); [x] no emoji; [x] one icon set; [x] type weights 400/500 (Anton single weight), no tracked uppercase labels, no italic; [x] no exclamation marks/greeting headline; [x] tabular numerals; [x] radii nested; [x] buttons share radius; [x] hero has real product cards; [x] first screen composed (headline, drop zone, carousel peeking); [x] no bouncy/looping motion except the pausable carousel; [x] template check: headline, Takeout card and "your twin" credit are specific to this product.
- RTL/CJK items not applicable (English only).

## Per-screen evidence (live, backend session with Takeout.zip)
Tested through a second Vite dev server on :3001 proxying /v1 to :8000 (needed because the :3000 server serves stale Tailwind; see audit 4). The :3000 server was left running and untouched.
- Landing 1280: Anton headline spans the width, drop zone beside the intro, carousel with avatar card (blue bust) in front, keyboard focus ring visible on the carousel buttons, card auto-rotates. 360: headline stacks to three lines, drop zone and carousel fit; scrollWidth 360; no target under 44 px.
- Processing 1280: Anton heading, three-step list with check marks, black progress bar.
- Chat 1280/768/360: avatar on grey stage (the only colour), black user bubbles, white twin bubbles with hairline, quiet footer "From your stats" with thumbs, hairline suggestion chips, Speak switch, mic, Wrapped link, menu. "What do you think? Am I interested in boxing?" gave the "no" verdict with the offer text and no citations ("From your stats"); "yes" gave the explanation, also "From your stats". No horizontal scroll, all targets >= 44 px at 360 and 768.
- Wrapped 768/360: all 9 slides alternate light grey and black, giant Anton figures, hairline kicker and credit, progress segments, long titles and archetype fit, Download image button on slide 9, Back to chat. No overflow. (The built-in pane throttles animation, so transitions looked slow in screenshots; the DOM was correct.)
- 404 360: Anton "NOT FOUND", "Back to the start" 152x44.
- Session deleted through "Delete my data"; temp servers on :3001 and :8765 stopped; viewport reset to desktop; temp `vite.live.config.js` removed.

## Files changed
This run: `frontend/tailwind.config.js` (card, popover colours), new `frontend/src/components/ui/Carousel3D.test.jsx` (5 tests: arrow, Home/End and buttons stepping with wrap-around, auto-rotation, pause on hover/focus/button, static and no pause button under reduced motion).
Earlier run (kept): `index.css`, `tailwind.config.js`, all pages, chat components and avatar files in `git status`, new `components/ui/{Carousel3D,Credit,SkipLink,focus}`, `components/landing/LandingCards.jsx`, `public/fonts/Anton-Regular.ttf` and `OFL.txt`, tests for Landing, Wrapped, Chat suggestions.

## Results
- `npm run lint`: 0 warnings. `npm run test`: 16 files, 52 tests passed (was 15 files, 47). `npm run build`: ok; main entry chunk `index` 56.19 kB gzip (limit 150). Lazy chunks: Landing 22, Wrapped 38, Chat 8, AvatarStage 290 kB gzip (lazy, three.js).
- Greps G-01..G-18 (with `$X`): all 0 lines (G-12..G-14 not run, gated).

## Deviations and not done
- The :3000 dev server needs a restart to pick up the Tailwind config (avatar colour and card backgrounds are missing there until then). I did not stop it as instructed.
- Chat title is visually hidden below 640 px (screen-reader only) to save space.
- Avatar "poster" is a flat blue bust, standing in for the VRM; the live 3D avatar renders with its own colours in chat.
- Wrapped ignores avatar colour (no avatar on that screen).
