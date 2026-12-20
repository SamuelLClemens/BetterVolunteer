"""BV-LANG3 (2026-12-20): the 14 translated languages are live after the agent review, so hreflang and the sitemap name them and their data texts exist."""

import json
import re
from pathlib import Path

import pytest

from apps.core import languages

pytestmark = pytest.mark.shipped_languages
ROOT = Path(__file__).resolve().parents[3]
OTHERS = (
    "he",
    "ar",
    "ru",
    "es",
    "fr",
    "pt-br",
    "de",
    "zh-hans",
    "hi",
    "vi",
    "tl",
    "ko",
    "uk",
    "am",
)


def test_every_language_is_live_with_the_review_date():
    entries = json.loads((ROOT / "data/languages.json").read_text(encoding="utf-8"))["languages"]
    assert set(OTHERS) <= set(languages.live_languages())
    for code in OTHERS:
        assert entries[code]["status"] == "live"
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", entries[code]["reviewed_on"])


def test_a_live_language_is_indexable_and_in_hreflang_and_the_sitemap(client, db):
    response = client.get("/ru/levels/")
    assert "noindex" not in response.get("X-Robots-Tag", "")
    assert 'hreflang="am"' in response.content.decode()
    assert "/he/" in client.get("/sitemap.xml").content.decode()


def test_the_data_texts_have_a_line_in_every_language():
    links = json.loads((ROOT / "data/external-links.json").read_text(encoding="utf-8"))["markets"]
    days = json.loads((ROOT / "data/national-days.json").read_text(encoding="utf-8"))["days"]
    for items in links.values():
        for item in items:
            assert all(item["text"].get(code) for code in OTHERS), item["name"]
    for day in days:
        assert all(day["title"].get(c) and day["summary"].get(c) for c in OTHERS), day["id"]
