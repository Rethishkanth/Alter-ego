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
