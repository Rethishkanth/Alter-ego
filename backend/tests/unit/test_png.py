import io
import json

from PIL import Image

from app.services.scorecard.archetypes import pick_archetype
from app.services.scorecard.captions import TEMPLATE_HEADLINE
from app.services.scorecard.metrics import compute_metrics
from app.services.scorecard.render_png import render_card, sanitize_payload
from tests.unit.test_metrics import T0, row

from datetime import timedelta  # isort: skip


def _card(events=151, headline="Wrapped, made locally", source="llm"):
    rows = [row(T0 + timedelta(hours=i * 5), pk=i % 40,
                category=["programming", "news_politics", "self_help_mental_health", "music"][i % 4],
                mood=["anxious", "dark", "calm", "funny"][i % 4], channel=f"Secret Channel {i % 6}",
                title=f"Secret Title {i % 40}", wc=3) for i in range(events)]
    metrics = compute_metrics(rows, "UTC")
    archetype = pick_archetype(metrics)
    return {"metrics": metrics, "archetype": archetype, "headline": headline, "captions_source": source}


def test_sanitize_payload_allowlist():
    blob = json.dumps(sanitize_payload(_card())).lower()
    for banned in ("title", "video_id", "channel", "secret", "anxious", "dark", "self-help",
                   "mental health", "news and politics", "self_help_mental_health", "news_politics"):
        assert banned not in blob, banned


def test_events_rounded_to_10():
    assert sanitize_payload(_card(151))["events_rounded"] == 150
    assert sanitize_payload(_card(155))["events_rounded"] == 160
    assert sanitize_payload(_card(144))["events_rounded"] == 140


def test_headline_only_when_llm_and_valid():
    assert sanitize_payload(_card())["headline"] == "Wrapped, made locally"
    assert sanitize_payload(_card(source="template"))["headline"] == TEMPLATE_HEADLINE
    assert sanitize_payload(_card(headline="Politics all year"))["headline"] == TEMPLATE_HEADLINE


def test_render_png_header_and_size():
    data = render_card(sanitize_payload(_card()))
    assert data.startswith(b"\x89PNG")
    im = Image.open(io.BytesIO(data))
    assert im.size == (1080, 1350) and im.mode == "RGB"


# ---- editorial look ---------------------------------------------------------------------------

PAGE = (237, 237, 236)
INK = (10, 10, 10)


def _img(payload):
    return Image.open(io.BytesIO(render_card(payload))).convert("RGB")


def _payload(**over):
    p = sanitize_payload(_card())
    p.update(over)
    return p


def _near(a, b, tol=4):
    return all(abs(x - y) <= tol for x, y in zip(a, b, strict=True))


def test_background_is_flat_grey_no_gradient():
    im = _img(_payload())
    assert im.size == (1080, 1350)
    for corner in ((0, 0), (1079, 0), (0, 1349), (1079, 1349)):
        assert im.getpixel(corner) == PAGE
    # left margin sampled top, middle and bottom: the same near-grey, so no purple/orange gradient
    samples = [im.getpixel((20, y)) for y in (30, 675, 1320)]
    assert samples[0] == samples[1] == samples[2]
    assert max(samples[0]) - min(samples[0]) <= 3


def test_card_is_monochrome_with_ink_present():
    im = _img(_payload())
    colours = {c for _, c in im.getcolors(maxcolors=100000)}
    assert INK in colours
    assert all(max(c) - min(c) <= 3 for c in colours)  # no colour at all


def _ink_bbox(payload, top, bottom):
    im = _img(payload).crop((0, top, 1080, bottom))
    dark = im.convert("L").point(lambda v: 255 if v < 60 else 0)
    return dark.getbbox()


def test_text_is_rendered_from_metrics():
    p = _payload()
    assert p["events"] == 151 and sanitize_payload(_card())["events_rounded"] == 150
    from app.services.scorecard.render_png import _quiet_lines, _stats
    stats = dict(_stats(p))
    assert stats["151"].startswith("watches over ")
    assert any("Top topics" in ln for ln in _quiet_lines(p))
    assert _ink_bbox(p, 140, 700) is not None  # archetype hero is drawn


def test_very_long_archetype_name_fits_inside_margins():
    name = "The Extraordinarily Dedicated Connoisseur Of Obscure Documentary Rewatching"
    im = _img(_payload(archetype=name, tagline="word " * 60, trait="X" * 200))
    box = _ink_bbox(_payload(archetype=name), 130, 1250)
    assert box and box[0] >= 60 and box[2] <= 1080 - 60
    assert im.size == (1080, 1350)
    # nothing painted in the outer margins
    for x in (5, 1074):
        assert all(im.getpixel((x, y)) == PAGE for y in range(0, 1350, 7))


def test_single_category_missing_trait_and_empty_moods():
    p = _payload(topics=[{"label": "gaming", "pct": 100}], trait=None, moods=[], peak_hour=None)
    im = _img(p)
    assert im.size == (1080, 1350)
    from app.services.scorecard.render_png import _quiet_lines
    assert _quiet_lines(p) == ["Top topics: gaming 100%"]


def test_no_topics_no_events_edge():
    p = _payload(topics=[], moods=[], events=0, span_days=0, longest_binge=0, longest_streak_days=0)
    assert _img(p).size == (1080, 1350)


def test_sensitive_category_never_in_payload_or_lines():
    from app.services.scorecard.render_png import _quiet_lines
    payload = sanitize_payload(_card())
    lines = " ".join(_quiet_lines(payload)).lower()
    for banned in ("self-help", "mental health", "news and politics", "politics"):
        assert banned not in lines
    assert all(t["label"].lower() not in ("self-help and mental health",) for t in payload["topics"])
