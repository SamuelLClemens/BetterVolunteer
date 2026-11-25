"""The BZ2 seed (company volunteering): Sunrise Cafe's team shows exactly the figures `docs/TESTING.md` promises, one under the floor and hidden, Riverside's hours report lists the grant, the join flow can be tried by Sam, and no colleague becomes an Active member (so the benefit engine and the Clock's lines are as before)."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.company import config, grantlines, report, teamdays
from apps.company.models import Employee, TeamDay, WorkDomain
from apps.levels import services as levels
from apps.orgs.models import Organization
from apps.sandbox.people import BY_KEY, COLLEAGUES, PEOPLE

pytestmark = pytest.mark.django_db
ALL = {
    "join_enabled": True,
    "team_enabled": True,
    "public_enabled": True,
    "team_days_enabled": True,
    "grants_enabled": True,
}


@pytest.fixture
def forced(monkeypatch):
    """The five switches as the sandbox forces them ON (the test settings read the file unforced)."""
    base = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(base, **ALL))


@pytest.fixture
def cafe(seeded):
    return Organization.objects.get(name="Sunrise Cafe", kind="business")


@pytest.fixture
def garden(seeded):
    return Organization.objects.get(name="Riverside Garden Collective")


def figures(business):
    built = report.of(business)
    return {str(row.label): row.cell for _title, rows in built.groups for row in rows}


def test_sunrise_cafe_shows_the_figures_the_test_list_promises(cafe, forced):
    shown = figures(cafe)
    assert shown["Colleagues on the team"].text == "14"
    assert shown["Colleagues whose hours count"].text == "12"
    assert (
        shown["Colleagues who volunteered"].text == "11"
    )  # colleague 12 ticked after the day, 13 and 14 never
    assert shown["Verified hours"].text == "25"  # 25.5: nine at 2.5 hours and two at 1.5
    assert shown["Nonprofits helped"].text == "1"
    assert shown["Colleagues at team days"].state == "hidden"  # nine people: under the floor
    assert shown["Volunteer grant pledged"].text == "$255"
    assert shown["Paid volunteer hours offered each year"].text == "16"
    assert shown["Share of them used this year"].text.endswith("%")
    assert shown["Spring giving: goal 50 hours"].text == "25 hours"


def test_riverside_reads_the_grant_on_its_hours_report(garden, cafe, forced):
    today = timezone.localdate()
    (line,) = grantlines.lines(garden, today - timedelta(days=29), today)
    assert (line.business, line.rate, line.people, line.hours, line.amount) == (
        cafe,
        "$10",
        11,
        "25.5",
        "$255",
    )


def test_one_team_day_is_accepted_and_one_waits_for_riverside(garden, cafe):
    waiting, accepted = teamdays.inbox(garden)
    assert [(row.business, row.event.title, row.expected) for row in waiting] == [
        (cafe, "Plant the spring beds", 10)
    ]
    assert accepted == []  # the accepted day is the past one, so nothing is still to come
    assert TeamDay.objects.get(state="accepted").event.title == "Tree walk and weeding (past day)"


def test_sam_can_try_the_join_flow_because_he_is_on_no_team(cafe):
    assert not Employee.objects.filter(member__email="seasoned.volunteer@example.com").exists()
    assert list(WorkDomain.objects.values_list("domain", "checked")) == [
        ("sunrisecafe.example.com", True)
    ]


def test_no_colleague_is_active_so_the_benefit_engine_is_untouched(seeded):
    users = get_user_model().objects.filter(email__startswith="colleague")
    assert users.count() == COLLEAGUES
    assert not any(levels.membership(user).active for user in users)


def test_bea_reads_the_team_section_on_the_cafes_page(seeded, web, cafe, forced):
    web.force_login(get_user_model().objects.get(email=BY_KEY["business"].email))
    html = web.get(cafe.get_absolute_url()).content.decode()
    assert "Your company&#x27;s volunteering" in html or "Your company's volunteering" in html
    assert "Volunteer grant" in html and "Fewer than 10" in html


def test_gus_is_a_test_person_and_the_colleagues_are_not(seeded):
    assert "gus" in {person.key for person in PEOPLE}
    assert not any(person.key.startswith("colleague") for person in PEOPLE)


def test_no_new_person_was_made(seeded):
    assert get_user_model().objects.count() == len(BY_KEY)
