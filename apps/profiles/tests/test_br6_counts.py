"""BR6: a count label follows its number (one, two, many) in English and Hebrew, and the weekly run on the profile and the monthly rhythm on Quests are named as two measures."""

import re
from types import SimpleNamespace

import pytest
from django.template.loader import render_to_string
from django.utils import translation

from apps.profiles.tests.conftest import give_hours

LABEL = re.compile(r'<span class="stat-label">(?:<a [^>]*>)?([^<]+)')


def labels(client, lang):
    return LABEL.findall(client.get(f"/{lang}/profile/").content.decode())


def test_one_of_each_reads_in_the_singular_in_english(client, volunteer, org):
    give_hours(volunteer, org, 1)
    client.force_login(volunteer)
    found = labels(client, "en")
    assert found[:3] == ["Verified hour", "Day volunteered", "Nonprofit"]


def test_many_reads_in_the_plural_in_english(client, climber):
    client.force_login(climber)
    found = labels(client, "en")
    assert found[:2] == ["Verified hours", "Days volunteered"] and found[3] == "Causes stamped"


def test_hebrew_has_a_singular_and_a_plural_label(client, volunteer, org):
    give_hours(volunteer, org, 1)
    client.force_login(volunteer)
    assert labels(client, "he")[:3] == ["שעה מאומתת", "יום התנדבות", "עמותה"]
    give_hours(volunteer, org, 30, first_day=3)
    found = labels(client, "he")
    assert found[:2] == ["שעות מאומתות", "ימי התנדבות"] and found[3] == "תחומי פעילות שנחתמו"


@pytest.mark.parametrize(
    ("lang", "months", "text"),
    [
        ("en", 1, "Monthly rhythm: 1 month in a row"),
        ("en", 11, "Monthly rhythm: 11 months in a row"),
        ("he", 1, "הקצב החודשי: חודש 1 ברצף"),
        ("he", 11, "הקצב החודשי: 11 חודשים ברצף"),
    ],
)
def test_the_rhythm_names_its_measure(lang, months, text):
    rhythm = SimpleNamespace(months=months, this_month=True, pause_free=True)
    with translation.override(lang):
        assert text in render_to_string("quests/_rhythm.html", {"rhythm": rhythm})


@pytest.mark.parametrize(
    ("lang", "weeks", "text"),
    [
        ("en", 1, "Longest weekly run: 1 week in a row"),
        ("en", 47, "Longest weekly run: 47 weeks in a row"),
        ("he", 1, "הרצף השבועי הארוך ביותר: שבוע 1 ברצף"),
        ("he", 4, "הרצף השבועי הארוך ביותר: 4 שבועות ברצף"),
    ],
)
def test_the_badge_names_the_weekly_run(lang, weeks, text):
    from django.utils.translation import ngettext  # noqa: PLC0415

    with translation.override(lang):
        made = ngettext(
            "Longest weekly run: %(weeks)s week in a row",
            "Longest weekly run: %(weeks)s weeks in a row",
            weeks,
        ) % {"weeks": weeks}
    assert made == text
