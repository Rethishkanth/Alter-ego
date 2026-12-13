"""Offline PNG card. Only an allowlisted, privacy-safe payload ever reaches the renderer."""
from __future__ import annotations

import io

from PIL import Image, ImageDraw, ImageFont

from app.core.config import BACKEND_DIR
from app.services.scorecard.captions import HIDDEN_MOODS, TEMPLATE_HEADLINE, headline_ok, safe_metrics

WIDTH, HEIGHT = 1080, 1350
FONT_DIR = BACKEND_DIR / "app" / "assets" / "fonts"
FOOTER = "Alter-ego, made locally"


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


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    if FONT_DIR.is_dir():
        files = sorted(FONT_DIR.glob("Inter-*.ttf"))
        want = [f for f in files if ("Bold" in f.name) == bold] or files
        if want:
            try:
                return ImageFont.truetype(str(want[0]), size)
            except OSError:
                pass
    return ImageFont.load_default(size=size)


def _gradient() -> Image.Image:
    top, bottom = (88, 28, 135), (234, 88, 12)
    img = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        color = tuple(round(a + (b - a) * t) for a, b in zip(top, bottom, strict=True))
        draw.line([(0, y), (WIDTH, y)], fill=color)
    return img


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


def _rows(p: dict) -> list[str]:
    rows = [f"{p['events_rounded']} videos in {p['span_days']} days"]
    if p["topics"]:
        rows.append("Top topics: " + ", ".join(f"{t['label']} {t['pct']}%" for t in p["topics"][:2]))
    peak = f", peak hour {p['peak_hour']:02d}:00" if p["peak_hour"] is not None else ""
    rows.append(f"{p['night_pct']}% of watching after 10 pm{peak}")
    rows.append(f"Longest binge {p['longest_binge']} videos, streak {p['longest_streak_days']} days")
    if p["moods"]:
        rows.append("Vibes: " + ", ".join(p["moods"]))
    return rows[:5]


def render_card(payload: dict) -> bytes:
    img = _gradient()
    draw = ImageDraw.Draw(img)
    margin = 80
    max_w = WIDTH - 2 * margin
    white, soft = (255, 255, 255), (255, 237, 213)

    draw.text((margin, 90), payload["headline"], font=_font(44), fill=soft)
    y = 200
    big = _font(96, bold=True)
    for line in _wrap(draw, payload["archetype"], big, max_w):
        draw.text((margin, y), line, font=big, fill=white)
        y += 112
    y += 16
    tag = _font(46)
    for line in _wrap(draw, payload["tagline"], tag, max_w):
        draw.text((margin, y), line, font=tag, fill=soft)
        y += 62
    if payload.get("trait"):
        y += 10
        draw.text((margin, y), f"Also: {payload['trait']}", font=_font(40), fill=white)
        y += 60

    y = y + 30
    for row in _rows(payload):
        size = 42
        row_font = _font(size)
        while size > 20 and draw.textlength(row, font=row_font) > max_w - 72:
            size -= 2
            row_font = _font(size)
        draw.rounded_rectangle((margin, y, WIDTH - margin, y + 90), radius=28, fill=(0, 0, 0))
        draw.text((margin + 36, y + 45), row, font=row_font, fill=white, anchor="lm")
        y += 106
    draw.text((margin, HEIGHT - 80), FOOTER, font=_font(36), fill=soft)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
