"""Offline PNG card. Only an allowlisted, privacy-safe payload ever reaches the renderer."""
from __future__ import annotations

import io

from PIL import Image, ImageDraw, ImageFont

from app.core.config import BACKEND_DIR
from app.services.scorecard.captions import HIDDEN_MOODS, TEMPLATE_HEADLINE, headline_ok, safe_metrics

WIDTH, HEIGHT = 1080, 1350
FONT_DIR = BACKEND_DIR / "app" / "assets" / "fonts"
FOOTER = "Alter-ego, made locally"
CREDIT = "your twin"

# Editorial monochrome palette. Muted/secondary greys keep >= 4.5:1 on the page colour.
PAGE = (237, 237, 236)
INK = (10, 10, 10)
SECONDARY = (64, 64, 64)
MUTED = (96, 96, 96)
HAIR = (178, 178, 176)
MARGIN = 72


def sanitize_payload(scorecard: dict) -> dict:
    """Allowlist only: no titles, video ids, channel names, times, sensitive topics or anxious/dark moods."""
    metrics = scorecard["metrics"]
    archetype = scorecard["archetype"]
    headline = TEMPLATE_HEADLINE
    candidate = str(scorecard.get("headline") or "")
    if scorecard.get("captions_source") == "llm" and headline_ok(candidate, safe_metrics(metrics, archetype)):
        headline = candidate.strip()
    topics = [{"label": c["label"], "pct": round(100 * c["share"])}
              for c in metrics.get("top_categories", []) if not c.get("sensitive")][:3]
    moods = [m["key"] for m in metrics.get("mood_mix", []) if m["key"] not in HIDDEN_MOODS][:3]
    trait = archetype.get("trait")
    return {
        "archetype": archetype["name"],
        "tagline": archetype["tagline"],
        "trait": trait["name"] if trait else None,
        "events": int(metrics["events"]),
        "events_rounded": int(metrics["events"] / 10 + 0.5) * 10,
        "span_days": metrics["span_days"],
        "topics": topics,
        "night_pct": round(100 * metrics["night_share"]),
        "peak_hour": metrics["peak_hour"],
        "longest_streak_days": metrics["longest_streak_days"],
        "longest_binge": metrics["longest_binge"],
        "moods": moods,
        "headline": headline,
    }


def _sans(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    """Body face: Inter if someone drops it into the fonts folder, else Pillow's built-in sans."""
    files = sorted(FONT_DIR.glob("Inter-*.ttf")) if FONT_DIR.is_dir() else []
    for f in files:
        if "Bold" not in f.name:
            try:
                return ImageFont.truetype(str(f), size)
            except OSError:
                break
    return ImageFont.load_default(size=size)


def _display(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(FONT_DIR / "Anton-Regular.ttf"), size)
    except OSError:
        return ImageFont.load_default(size=size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if current and draw.textlength(trial, font=font) > max_w:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def _ellipsize(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> str:
    if draw.textlength(text, font=font) <= max_w:
        return text
    while text and draw.textlength(text + "\u2026", font=font) > max_w:
        text = text[:-1]
    return text.rstrip() + "\u2026"


def _wrap_limited(draw, text: str, font, max_w: int, max_lines: int) -> list[str]:
    """Wrap to max_lines; the last visible line is cut with an ellipsis only when text would overflow."""
    lines = _wrap(draw, text, font, max_w)
    if len(lines) <= max_lines:
        return [_ellipsize(draw, ln, font, max_w) for ln in lines]
    kept = lines[:max_lines]
    kept[-1] = _ellipsize(draw, kept[-1] + " " + " ".join(lines[max_lines:]), font, max_w)
    return [_ellipsize(draw, ln, font, max_w) for ln in kept]


def _fit_display(draw: ImageDraw.ImageDraw, text: str, max_w: int, max_h: int):
    """Largest Anton size whose (up to three) wrapped lines fit the width and height budget."""
    text = " ".join(text.upper().split()) or "ALTER-EGO"
    for size in range(460, 39, -4):
        font = _display(size)
        lines = _wrap(draw, text, font, max_w)
        if len(lines) > 3 or any(draw.textlength(ln, font=font) > max_w for ln in lines):
            continue
        cap = draw.textbbox((0, 0), "H", font=font, anchor="ls")[1] * -1
        if cap + (len(lines) - 1) * round(cap * 1.12) <= max_h:
            return font, lines, cap
    font = _display(40)
    cap = -draw.textbbox((0, 0), "H", font=font, anchor="ls")[1]
    lines = [_ellipsize(draw, ln, font, max_w) for ln in _wrap(draw, text, font, max_w)[:3]]
    return font, lines, cap


def _plural(n: int, one: str, many: str) -> str:
    return one if n == 1 else many


def _stats(p: dict) -> list[tuple[str, str]]:
    """Big figure plus its quiet label; every figure comes straight from the payload."""
    peak = f"\npeak hour {p['peak_hour']:02d}:00" if p["peak_hour"] is not None else ""
    span = p["span_days"]
    return [
        (f"{p['events']:,}",
         f"{_plural(p['events'], 'watch', 'watches')} over {span} {_plural(span, 'day', 'days')}"),
        (f"{p['night_pct']}%", f"of watching after 10 pm{peak}"),
        (str(p["longest_binge"]), f"{_plural(p['longest_binge'], 'video', 'videos')} in your longest binge"),
        (str(p["longest_streak_days"]),
         f"{_plural(p['longest_streak_days'], 'day', 'days')} in your longest streak"),
    ]


def _quiet_lines(p: dict) -> list[str]:
    out = []
    if p["topics"]:
        out.append("Top topics: " + ", ".join(f"{t['label']} {t['pct']}%" for t in p["topics"][:2]))
    if p["moods"]:
        out.append("Vibes: " + ", ".join(p["moods"]))
    return out


def render_card(payload: dict) -> bytes:
    img = Image.new("RGB", (WIDTH, HEIGHT), PAGE)
    draw = ImageDraw.Draw(img)
    max_w = WIDTH - 2 * MARGIN
    right = WIDTH - MARGIN

    # Footer (anchored to the bottom).
    foot_rule = HEIGHT - 120
    draw.rectangle((MARGIN, foot_rule, right, foot_rule + 2), fill=INK)
    small = _sans(26)
    draw.text((MARGIN, HEIGHT - 66), FOOTER, font=small, fill=MUTED, anchor="ls")
    draw.text((right, HEIGHT - 66), CREDIT, font=small, fill=MUTED, anchor="rs")
    # The em dash is drawn as a rule: Pillow's built-in face has no such glyph.
    dash_x = right - round(draw.textlength(CREDIT + " ", font=small)) - 26
    draw.rectangle((dash_x, HEIGHT - 76, dash_x + 22, HEIGHT - 75), fill=MUTED)

    # Stats block (anchored above the footer): 2x2 grid of figures, then quiet lines.
    num_font, label_font, quiet_font = _display(84), _sans(24), _sans(26)
    quiet: list[str] = []
    for text in _quiet_lines(payload):
        quiet += _wrap_limited(draw, text, quiet_font, max_w, 2)
    quiet_h = len(quiet) * 38 + (14 if quiet else 0)
    cell_h, col_w = 176, max_w // 2
    grid_h = 2 * cell_h
    stats_top = foot_rule - 36 - quiet_h - grid_h
    draw.rectangle((MARGIN, stats_top, right, stats_top + 2), fill=INK)
    for i, (num, label) in enumerate(_stats(payload)):
        cx = MARGIN + (i % 2) * col_w
        cy = stats_top + (i // 2) * cell_h
        pad = 0 if i % 2 == 0 else 28
        if i >= 2:
            draw.rectangle((MARGIN, cy, right, cy + 1), fill=HAIR)
        if i % 2 == 1:
            draw.rectangle((cx, cy + 20, cx + 1, cy + cell_h - 20), fill=HAIR)
        tx, inner = cx + pad, col_w - pad - 20
        draw.text((tx, cy + 104), num, font=num_font, fill=INK, anchor="ls")
        shown = [_ellipsize(draw, ln, label_font, inner) for ln in label.split("\n")[:2]]
        for j, ln in enumerate(shown):
            draw.text((tx, cy + 140 + j * 28), ln, font=label_font, fill=MUTED, anchor="ls")
    qy = stats_top + grid_h + 14
    draw.rectangle((MARGIN, stats_top + grid_h, right, stats_top + grid_h + 1), fill=HAIR)
    for line in quiet:
        qy += 38
        draw.text((MARGIN, qy - 8), line, font=quiet_font, fill=SECONDARY, anchor="ls")

    # Header.
    draw.text((MARGIN, 88), payload["headline"], font=_sans(28), fill=MUTED, anchor="ls")
    draw.rectangle((MARGIN, 116, right, 118), fill=INK)

    # Caption + trait sit directly under the archetype; reserve their height first.
    tag_font, trait_font = _sans(38), _sans(28)
    tag_lines = _wrap_limited(draw, payload["tagline"], tag_font, max_w, 3)
    trait = payload.get("trait")
    below_h = 36 + len(tag_lines) * 52 + (22 + 36 if trait else 0)
    top, bottom = 160, stats_top - 36 - below_h
    font, lines, cap = _fit_display(draw, payload["archetype"], max_w, max(bottom - top, 120))
    pitch = round(cap * 1.12)
    y = top + cap
    for line in lines:
        draw.text((MARGIN - 4, y), line, font=font, fill=INK, anchor="ls")
        y += pitch
    y += 36 - pitch + 36
    for line in tag_lines:
        draw.text((MARGIN, y), line, font=tag_font, fill=SECONDARY, anchor="ls")
        y += 52
    if trait:
        y += 10
        draw.text((MARGIN, y), _ellipsize(draw, f"Also: {trait}", trait_font, max_w),
                  font=trait_font, fill=MUTED, anchor="ls")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
