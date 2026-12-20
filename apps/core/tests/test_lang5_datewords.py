"""BV-LANG5: a day and a month read right in every language (genitive month in ru and uk, lower-case short months in es and fr, German keeps its capital)."""

from datetime import date

import pytest
from django.template import Context, Template
from django.utils import translation

from apps.core.datewords import adapt, wdate_format

DAY = date(2026, 12, 20)

# language: (j F, j F Y, j M, j M Y)
EXPECTED = {
    "en": ("20 December", "20 December 2026", "20 Dec", "20 Dec 2026"),
    "ru": ("20 декабря", "20 декабря 2026", "20 дек", "20 дек 2026"),
    "uk": ("20 грудня", "20 грудня 2026", "20 гру", "20 гру 2026"),
    "es": ("20 diciembre", "20 diciembre 2026", "20 dic", "20 dic 2026"),
    "fr": ("20 décembre", "20 décembre 2026", "20 déc", "20 déc 2026"),
    "de": ("20 Dezember", "20 Dezember 2026", "20 Dez", "20 Dez 2026"),
}


@pytest.mark.parametrize("lang", sorted(EXPECTED))
def test_filter_text_per_language(lang):
    with translation.override(lang):
        out = tuple(wdate_format(DAY, f) for f in ("j F", "j F Y", "j M", "j M Y"))
    assert out == EXPECTED[lang]


@pytest.mark.parametrize("lang", ["ru", "uk", "es", "fr", "de", "en"])
def test_template_filter_is_available_without_load(lang):
    with translation.override(lang):
        out = Template('{{ d|wdate:"j F" }}|{{ d|wdate:"j M" }}').render(Context({"d": DAY}))
    assert out == "|".join((EXPECTED[lang][0], EXPECTED[lang][2]))


def test_empty_value_renders_empty():
    assert Template('{{ d|wdate:"j F" }}').render(Context({"d": None})) == ""


def test_month_alone_stays_nominative_and_english_is_unchanged():
    assert adapt("F Y", "ru") == "F Y"
    assert adapt("j F Y", "en") == "j F Y"
    assert adapt("j M", "de") == "j M"
    assert adapt("j M", "es") == "j b"


def test_no_template_uses_the_raw_month_formats():
    from pathlib import Path

    bad = []
    for path in Path("apps").rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        for fmt in ('|date:"j F', '|date:"j M', '|date:"M"'):
            if fmt in text:
                bad.append(f"{path}: {fmt}")
    assert not bad, bad
