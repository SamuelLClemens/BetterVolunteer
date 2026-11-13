"""SU1: the metro report: counts per country and metro, floors under 10, the gate, the proposal, staff-only pages and the separation of the two countries."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.events.tests.conftest import make_day
from apps.orgs.models import Organization
from apps.orgs.tests.su1_data import entries, page
from apps.waitlist import metro_report
from apps.waitlist.models import Entry

pytestmark = pytest.mark.django_db
NOW = timezone.now


def nonprofit(name, country, city, status="approved"):
    return Organization.objects.create(
        kind="nonprofit", name=name, slug=name.lower().replace(" ", "-"), country=country,
        city=city, status=status,
    )  # fmt: skip


def waiting(n, country, city, start=0):
    for i in range(start, start + n):
        Entry.objects.create(
            email=f"w{country}{city[:3]}{i}@example.com".lower(), door="member", country=country,
            language="en", city=city, consent_version="1", consent_at=NOW(), confirmed_at=NOW(),
        )  # fmt: skip


def members(django_user_model, n, country, city, start=0):
    for i in range(start, start + n):
        django_user_model.objects.create_user(
            f"m{country}{city[:3]}{i}@example.com", country=country, city=city
        )


def days(org, n, country="US", city="Brooklyn", **fields):
    for i in range(n):
        start = fields.get("starts_at") or NOW() + timedelta(days=2 + i % 20)
        make_day(org, country=country, city=city, **{**fields, "starts_at": start})


def row(code, metro_id):
    return next(r for r in metro_report.report(code) if r.metro and r.metro.id == metro_id)


def test_counts_per_metro_and_the_elsewhere_row(django_user_model):
    nonprofit("Brooklyn Pantry", "US", "Brooklyn")
    nonprofit("Queens Pantry", "US", "Queens, NY")
    nonprofit("Waiting Pantry", "US", "Brooklyn", status="pending")
    nonprofit("Austin Pantry", "US", "Austin")
    entries(("US", "100000001", "Brooklyn Food Pantry", "Brooklyn, NY"))
    page("US", "100000001", "We feed hungry families.")
    days(Organization.objects.get(name="Brooklyn Pantry"), 3)
    nyc = row("US", "nyc")
    assert (nyc.approved, nyc.pending, nyc.enriched, nyc.opportunities, nyc.nonprofits) == (
        2,
        1,
        1,
        3,
        1,
    )
    other = metro_report.report("US")[-1]
    assert other.metro is None and other.approved == 1 and other.name == metro_report.ELSEWHERE


def test_a_count_of_people_under_the_floor_reads_fewer_than_10_and_adds_nothing(django_user_model):
    members(django_user_model, 9, "US", "Brooklyn")
    waiting(9, "US", "Brooklyn")
    nyc = row("US", "nyc")
    assert (nyc.waiting_text, nyc.members_text) == ("fewer than 10", "fewer than 10")
    assert nyc.score == 0 and not nyc.proposed
    members(django_user_model, 1, "US", "Brooklyn", start=9)
    waiting(1, "US", "Brooklyn", start=9)
    nyc = row("US", "nyc")
    assert (nyc.waiting_text, nyc.members_text) == ("10", "10") and nyc.score == 20


def test_the_gate_needs_30_opportunities_from_10_nonprofits(monkeypatch):
    orgs = [nonprofit(f"Pantry {i}", "US", "Brooklyn") for i in range(10)]
    for org in orgs[:9]:
        days(org, 3)  # 27 from 9
    assert row("US", "nyc").status.label == "not yet"
    days(orgs[0], 3)  # 30 from 9
    status = row("US", "nyc").status
    assert not status.ready and status.reasons == ("9 of 10 nonprofits",)
    days(orgs[9], 1)  # 31 from 10
    assert row("US", "nyc").status.ready and row("US", "nyc").status.reasons == ()
    days(
        nonprofit("Far Pantry", "US", "Brooklyn"), 1, starts_at=NOW() + timedelta(days=45)
    )  # outside the window
    assert row("US", "nyc").opportunities == 31


def test_the_two_best_metros_of_a_country_are_proposed(django_user_model):
    for i in range(3):
        nonprofit(f"Brooklyn {i}", "US", "Brooklyn")
    for i in range(2):
        nonprofit(f"Boston {i}", "US", "Boston, MA")
    nonprofit("Chicago 0", "US", "Chicago, IL")
    rows = [r for r in metro_report.report("US") if r.metro and r.score]
    assert [(r.metro.id, r.rank, r.proposed) for r in rows] == [
        ("nyc", 1, True),
        ("bos", 2, True),
        ("chi", 3, False),
    ]
    assert row("US", "lax").rank > 3 and not row("US", "lax").proposed  # no score: never proposed


def test_the_report_never_mixes_the_two_countries(django_user_model):
    nonprofit("Brooklyn Pantry", "US", "Brooklyn")
    nonprofit("Tel Aviv Pantry", "IL", "Tel Aviv")
    members(django_user_model, 12, "US", "Tel Aviv")  # a US member who wrote an Israeli city
    members(
        django_user_model, 12, "IL", "Boston, MA", start=20
    )  # an Israeli member who wrote a US city
    waiting(12, "IL", "Brooklyn")
    us, il = metro_report.report("US"), metro_report.report("IL")
    assert {r.metro.country for r in us if r.metro} == {"US"} and {
        r.metro.country for r in il if r.metro
    } == {"IL"}
    assert row("US", "nyc").approved == 1 and row("IL", "tlv").approved == 1
    assert row("US", "bos").members == 0 and row("IL", "tlv").members == 0
    assert row("US", "nyc").waiting == 0 and row("IL", "tlv").waiting == 0
    assert (
        sum(r.members for r in us) == 12 and sum(r.members for r in il) == 12
    )  # each in its own "elsewhere"


@pytest.mark.parametrize(("code", "other"), [("US", "IL"), ("IL", "US")])
def test_an_instance_of_one_country_reports_only_that_country(settings, admin_client, code, other):
    settings.BV_COUNTRY = code
    assert metro_report.countries() == (code,)
    html = admin_client.get(reverse("admin:waitlist_entry_metros")).content.decode()
    names = {"US": "New York City", "IL": "Tel Aviv-Yafo"}
    assert names[code] in html and names[other] not in html and f"<h2>{other}</h2>" not in html


def test_the_page_is_staff_only_and_holds_no_personal_data(client, django_user_model, staff):
    members(django_user_model, 11, "US", "Brooklyn")
    waiting(11, "US", "Brooklyn")
    url = reverse("admin:waitlist_entry_metros")
    assert client.get(url).status_code == 302  # signed out: to the sign-in
    client.force_login(django_user_model.objects.create_user("ann@example.com"))
    assert client.get(url).status_code == 302  # a member who is not staff
    client.force_login(staff)
    response = client.get(url)
    html = response.content.decode()
    assert response.status_code == 200 and "New York City" in html and "(proposed)" in html
    assert "musbro" not in html.lower() and "wusbro" not in html.lower() and "Brooklyn" not in html
    assert "ready" in html or "not yet" in html


def test_the_invite_page_shows_each_launch_metros_gate_not_a_market_total(client, staff):
    client.force_login(staff)
    nonprofit("Brooklyn Pantry", "US", "Brooklyn")
    html = client.get(reverse("admin:waitlist_entry_invite_next")).content.decode()
    assert "New York City" in html and "not yet" in html
    assert "Upcoming volunteer days" not in html


def test_the_command_prints_the_report(capsys, django_user_model):
    members(django_user_model, 3, "US", "Brooklyn")
    nonprofit("Brooklyn Pantry", "US", "Brooklyn")
    call_command("metro_report", country="US")
    out = capsys.readouterr().out
    assert (
        "New York City" in out
        and "fewer than 10" in out
        and "Tel Aviv" not in out
        and "example.com" not in out
    )
