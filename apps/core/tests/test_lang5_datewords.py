"""BV-LANG5: a day and a month read right in every language (genitive month in ru and uk, lower-case short months in es and fr, German keeps its capital)."""

from datetime import date

import pytest
from django.template import Context, Template
from django.utils import translation

from apps.core.datewords import adapt, wdate_format, wdate_sentence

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
        for fmt in ('|date:"j F', '|date:"j M', '|date:"M"', '|date:"F Y"'):
            if fmt in text:
                bad.append(f"{path}: {fmt}")
    assert not bad, bad


# BV-LANG6: a month inside a sentence is lower case where the language writes it so; a heading keeps Django's capital.
# language: (heading "F Y", in a sentence)
MONTH_YEAR = {
    "en": ("December 2026", "December 2026"),
    "de": ("Dezember 2026", "Dezember 2026"),
    "ru": ("Декабрь 2026", "декабрь 2026"),
    "uk": ("Грудень 2026", "грудень 2026"),
    "es": ("diciembre 2026", "diciembre 2026"),
    "fr": ("décembre 2026", "décembre 2026"),
    "pt-br": ("dezembro 2026", "dezembro 2026"),
    "vi": ("Tháng 12 2026", "tháng 12 2026"),
}


@pytest.mark.parametrize("lang", sorted(MONTH_YEAR))
def test_month_year_heading_and_sentence(lang):
    with translation.override(lang):
        assert wdate_format(DAY, "F Y") == MONTH_YEAR[lang][0]
        assert wdate_sentence(DAY, "F Y") == MONTH_YEAR[lang][1]
        out = Template('{{ d|wdate:"F Y" }}|{{ d|wsent:"F Y" }}|{{ d|wsent:"j F" }}').render(
            Context({"d": DAY})
        )
    assert out.split("|")[:2] == list(MONTH_YEAR[lang])
    assert out.split("|")[2] == EXPECTED.get(lang, (None,))[0] or lang not in EXPECTED


def test_empty_sentence_value_renders_empty():
    assert Template('{{ d|wsent:"F Y" }}').render(Context({"d": None})) == ""


def test_goals_page_template_uses_the_sentence_filter():
    from pathlib import Path

    text = Path("apps/quests/templates/quests/goals.html").read_text(encoding="utf-8")
    assert 'month|wsent:"F Y"' in text


def test_russian_goals_sentence_reads_za_and_a_lower_case_month():
    from django.utils.translation import gettext

    msgid = (
        "Every verified volunteer hour in %(month)s fills one shared thermometer for its metro. "
        "It starts again on the 1st. Only verified hours count, and no person is named or ranked."
    )
    with translation.override("ru"):
        month = wdate_sentence(DAY, "F Y")
        text = gettext(msgid) % {"month": month}
    assert text.startswith("Каждый подтверждённый час волонтёрства за декабрь 2026 заполняет")
