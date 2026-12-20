"""BV-LANG4: the calendar's weekday and month words come from the locale, in the right case, in every language (tl and am have none from Django: config/locale and config/formats)."""

from datetime import date

import pytest
from django.template.defaultfilters import date as date_filter
from django.utils import dateformat, translation

from apps.events import monthgrid

DAY = date(2026, 12, 20)  # a Sunday
ALL = ("he", "ar", "ru", "es", "fr", "pt-br", "de", "zh-hans", "hi", "vi", "tl", "ko", "uk", "am")


@pytest.mark.parametrize("lang", ALL)
def test_no_english_weekday_or_month_word_in_any_language(lang):
    with translation.override(lang):
        words = [dateformat.format(DAY, shape) for shape in ("l", "D", "F", "M")]
    assert not {"Sunday", "Sun", "December", "Dec"} & set(words), (lang, words)


@pytest.mark.parametrize("lang", ["tl", "am"])
def test_tagalog_and_amharic_have_their_own_dates(lang):
    with translation.override(lang):
        full = date_filter(DAY, "DATE_FORMAT")
        month_year = date_filter(DAY, "YEAR_MONTH_FORMAT")
        month_day = date_filter(DAY, "MONTH_DAY_FORMAT")
    for text in (full, month_year, month_day):
        assert "Dec" not in text, (lang, text)
    assert "2026" in full and "20" in full


@pytest.mark.parametrize(("lang", "genitive"), [("ru", "декабря"), ("uk", "грудня")])
def test_russian_and_ukrainian_name_the_month_in_the_genitive_beside_a_day(lang, genitive):
    with translation.override(lang):
        assert genitive in monthgrid.label(DAY, 0)
        assert date_filter(DAY, "MONTH_DAY_FORMAT") == f"20 {genitive}"
        assert genitive in date_filter(DAY, "DATE_FORMAT")


def test_hebrew_label_uses_the_prefixed_month_and_english_keeps_its_word_order():
    with translation.override("he"):
        assert "בדצמבר" in monthgrid.label(DAY, 1)
    with translation.override("en"):
        assert monthgrid.label(DAY, 0).startswith("Sunday 20 December 2026")


@pytest.mark.parametrize("lang", ALL)
def test_the_calendar_headings_are_in_the_language(lang):
    with translation.override(lang):
        full, short = (str(word) for word in monthgrid.headings(lang)[0])
    assert full not in ("Monday", "Sunday") and short not in ("Mon", "Sun"), lang
