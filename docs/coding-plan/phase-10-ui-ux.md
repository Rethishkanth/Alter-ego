# Phase 10: UI/UX polish (entertainment theme, responsive, accessible)

## Goal

Make the app feel like a fun, polished entertainment product and work well on small screens and with a keyboard or screen reader. No new backend features. Fixes F-36, F-38, F-41 (bundle), F-43, F-44, F-45 and the remaining visual leftovers.

## Prerequisites

- Phase 09 checker verdict has zero FAIL.

## Safety rules for this phase

S1-S11. No remote fonts, images or scripts (local-first, privacy). Check `df -h /e` before `npm install`.

## Dependencies

Frontend add (dev): `eslint-plugin-jsx-a11y` (pin). Remove: none.

## Model needed

None.

---

## Task cards

### P10-T01 Theme and tokens

- `frontend/tailwind.config.js`: an entertainment palette as CSS variables in `src/index.css` (one dark theme: deep indigo background, hot pink and electric cyan accents, warm yellow highlight), a display font stack using system fonts only (for example `"Segoe UI", system-ui, sans-serif`), radius and shadow tokens. Text and background pairs must reach a contrast ratio of at least 4.5:1 for body text (document the main pairs and their ratios in the report).
- Copy tone: playful, warm, never clinical; the twin speaks as "your twin". Replace any remaining "algorithmic profile", "psychological", "autopsy" wording (`frontend/index.html` `<title>` becomes "Alter-ego | Meet your YouTube twin").
- Add `frontend/public/favicon.svg` (simple inline-drawn SVG) and point `index.html` to it (the current `/vite.svg` does not exist).

### P10-T02 Global CSS cleanup (`frontend/src/index.css`)

- Remove `overflow-hidden` from the `body` rule (F-44).
- Add a `@media (prefers-reduced-motion: reduce)` block that disables animations and transitions for the glitch, shake, grain and slide classes (`animation: none !important; transition: none !important;`).
- Remove or define every animation class used (`animate-noise` is used but undefined, F-43): after this phase `grep -rn "animate-noise" frontend/src` prints nothing unless it is defined in `tailwind.config.js`.
- Move any remaining inline `<style>` blocks in JSX into CSS files (F-38).

### P10-T03 Responsive layout

- No `h-screen` anywhere; full-height layouts use `min-h-[100dvh]` / `h-[100dvh]`.
- Chat page: below 768 px, avatar on top (`h-[40dvh]`) and chat below; from 768 px, side by side with a 5/7 column split; the composer stays visible above the mobile keyboard (`position: sticky; bottom: 0`).
- Wrapped page: slides fill the viewport on phones; text never overflows at 360 px width.
- Canvas: `dpr={[1, 1.5]}`; on `navigator.hardwareConcurrency <= 4` and width < 768 px, show the `AvatarPoster` instead of the 3D canvas (low-power mode, with a "Show 3D avatar" button).

### P10-T04 Accessibility

- Add `eslint-plugin-jsx-a11y` and `"plugin:jsx-a11y/recommended"` to `.eslintrc.cjs`; fix every finding (lint must stay at `--max-warnings 0`).
- Every icon-only button has an `aria-label`; visible focus styles via `focus-visible:` utilities on all interactive elements; a "Skip to chat" link on the chat page; the message list keeps `role="log"` and `aria-live="polite"`; spoken replies always have their text bubble (captions).
- The landing drop zone is reachable and operable by keyboard (Enter/Space opens the file dialog) and announces errors with `role="alert"`.

### P10-T05 Page states

Each page explicitly renders four states: loading (skeleton blocks, not spinner loops), empty, error (envelope message + Retry when `retryable`), success.

| Page | Empty state | Error state |
|---|---|---|
| Landing | n/a (upload form is the default) | Upload error panel with code-specific help (phase 05) |
| Processing | "No analysis yet" + link to upload | Failure card + Retry + upload another file |
| Chat | Greeting from the twin + 5 suggested questions | Inline error under the composer + Retry |
| Wrapped | "Your Wrapped needs a finished analysis" + link | Error card + Retry |

Landing also gets a collapsible "How to get your Takeout" panel: Google Takeout, select only "YouTube and YouTube Music", choose **JSON** for history, download the zip, drop it here; plus the privacy note "Runs on your computer. Nothing is uploaded to the internet."

### P10-T06 Bundle budget

Entry chunk (landing + processing) under 150 kB gzip; the chat chunk (three.js, three-vrm) and the Wrapped chunk (framer-motion) load lazily. If over budget, move imports behind `React.lazy` or dynamic `import()`; do not remove features.

### P10-T07 Tests (Vitest)

- `src/pages/LandingPage.test.jsx`: `shows takeout how-to panel`, `shows JSON help for UNSUPPORTED_FORMAT`, `drop zone is keyboard focusable`.
- `src/pages/ProcessingPage.test.jsx`: `failed job shows retry button`, `empty state links to upload`.
- `src/pages/ChatPage.test.jsx`: `empty chat shows suggested questions` (mock hooks).

### P10-T08 LIVE review

With `npm run dev -- --host 127.0.0.1` and the backend: check widths 360, 768 and 1280 px (browser devtools or the owner), keyboard-only flow (Tab through landing -> upload -> chat -> Wrapped), and reduced-motion (OS setting or devtools emulation). Write observations; screenshots optional (do not commit them).

### P10-T09 Report

## Delete list

None (remove code only inside files you edit; do not delete files).

## Do not touch

`backend/`, `frontend/src/api/`, avatar logic in `frontend/src/avatar/visemes.js`.

---

## Expected Outcome

| ID | Label | Check | Expected |
|---|---|---|---|
| P10-E01 | STATIC | `grep -rn "<style" frontend/src` | No output. |
| P10-E02 | STATIC | `grep -rn "h-screen" frontend/src` | No output. |
| P10-E03 | STATIC | `grep -n "@apply.*overflow-hidden" frontend/src/index.css` | No output. |
| P10-E04 | STATIC | `grep -c "prefers-reduced-motion" frontend/src/index.css` | `1` or more. |
| P10-E05 | STATIC | Global G-18 and `grep -rn "fonts.googleapis\|fonts.gstatic\|https://" frontend/index.html frontend/src --include=*.css --include=*.html` | No output for both. |
| P10-E06 | STATIC | `grep -n "favicon.svg" frontend/index.html && test -f frontend/public/favicon.svg` | One line; file exists. |
| P10-E07 | STATIC | `grep -rn "animate-noise" frontend/src` | No output (or the class is defined in `tailwind.config.js`; state which). |
| P10-E08 | STATIC | `grep -rn "focus-visible" frontend/src --include=*.jsx | wc -l` | `5` or more. |
| P10-E09 | STATIC | `grep -c "jsx-a11y" frontend/.eslintrc.cjs` and `grep -c "eslint-plugin-jsx-a11y" frontend/package.json` | `1` or more each. |
| P10-E10 | STATIC | `grep -rniE "autopsy|psycholog|algorithmic profile" frontend/src frontend/index.html` | No output. |
| P10-E11 | TEST | `cd frontend && npm run lint` | Exit 0 (includes jsx-a11y rules). |
| P10-E12 | TEST | `cd frontend && npm run test` | Exit 0; the 3 new page test files passed. |
| P10-E13 | TEST | `cd frontend && npm run build && "$PY" -I -c "import gzip,glob;f=glob.glob('dist/assets/index-*.js');print(max(len(gzip.compress(open(x,'rb').read())) for x in f)//1024)"` | Build exits 0; printed number `< 150` (kB gzip of the entry chunk). |
| P10-E14 | LIVE | P10-T08 review | Written observations for 360/768/1280 px, keyboard-only flow and reduced motion; no horizontal scrolling at 360 px. |

---

## Phase Report Template

Copy to `docs/coding-plan/reports/phase-10-report.md`:

```markdown
# Phase 10 report
PY=<interpreter path used>
Approvals received: <list or none>
Contrast pairs (foreground/background: ratio): <list>

| ID | Status (done/partial/not done/deviated/deferred (gate not approved)) | Evidence (command + actual output, or file:line) | Deviation notes |
|---|---|---|---|
| P10-E01 | | | |
| P10-E02 | | | |
| P10-E03 | | | |
| P10-E04 | | | |
| P10-E05 | | | |
| P10-E06 | | | |
| P10-E07 | | | |
| P10-E08 | | | |
| P10-E09 | | | |
| P10-E10 | | | |
| P10-E11 | | | |
| P10-E12 | | | |
| P10-E13 | | | |
| P10-E14 | | | |

## Files changed (created / modified / deleted)
## Decisions made during the phase
## Blockers / questions for the owner
```
