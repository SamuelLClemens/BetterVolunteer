"""Dashboard tests: what each kind of organization shows, which controls each role sees, the sponsorship plan hook and the query budget."""

from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.events import causes
from apps.events.models import EventCause, SignUp
from apps.events.tests.conftest import make_day
from apps.hours.models import HourEntry
from apps.orgs import dashboard
from apps.orgs.models import Membership

from .conftest import make_user, url

QUERY_BUDGET = 15  # reads for one dashboard, whatever the organization has done so far


def entry(user, org, status="verified", minutes=120):
    """An hour entry of a volunteer; a verified one carries the time it was decided."""
    now = timezone.now()
    decided = now if status == "verified" else None
    return HourEntry.objects.create(
        user=user, org=org, worked_on=now.date(), minutes=minutes, status=status, decided_at=decided
    )


def page(client, user, org, name="dashboard"):
    client.force_login(user)
    return client.get(url(name, org)).content.decode()


@pytest.fixture
def busy(org, django_user_model):
    """Verified, waiting and overdue hours, a day on now with sign-ups, a later day with a cause."""
    people = [make_user(django_user_model, f"vol{n}") for n in range(4)]
    entry(people[0], org, minutes=90)
    entry(people[1], org, minutes=150)
    entry(people[2], org, status="pending")
    old = entry(people[3], org, status="pending")
    HourEntry.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=10))
    now = timezone.now()
    started = {
        "starts_at": now - timedelta(hours=1),
        "ends_at": now + timedelta(hours=2),
        "timezone": "UTC",  # the calendar's month is the server's, so a venue on another clock would sit in the next month for an hour or two at a month's end
    }
    on_now = make_day(org, title="Pantry now", **started)
    later = make_day(org, title="Park cleanup", starts_at=now + timedelta(days=3), timezone="UTC")
    for person in people[:3]:
        SignUp.objects.create(event=on_now, user=person)
    EventCause.objects.create(event=later, cause=causes.choices()[0][0])
    return people


def test_a_new_nonprofit_shows_zero_and_names_the_next_step(client, org, owner):
    html = page(client, owner, org)
    assert 'class="home-figure">0<' in html and "Total Better Volunteer hours registered" in html
    assert "Pending logged hours" in html and 'class="btn-count">0<' in html
    assert "You have overdue entries" not in html and "Categories" not in html
    assert "No volunteer day today." in html and "Post your first volunteer day" in html
    assert "Verified hours appear here" in html and "Your team" in html
    assert "Posts to the community" not in html and "later release" not in html


def test_a_busy_nonprofit_shows_its_hours_days_and_causes(client, org, owner, busy):
    html = page(client, owner, org)
    assert 'class="home-figure">4<' in html  # 90 + 150 minutes
    assert 'class="btn-count">2<' in html and "Overdue: 1" in html
    assert "You have overdue entries" in html and "View overdue" in html
    assert "Pantry now" in html and "Signed up: 3" in html
    assert "Open the live check-in board" in html and "Park cleanup" in html
    assert "Vol0" in html and "1 h 30 min" in html  # recently verified hours
    assert "1 volunteer day" in html  # a dot on the calendar
    assert f"<li>{causes.label(causes.choices()[0][0])}</li>" in html


@pytest.mark.parametrize(
    ("who", "gear", "post"),
    [
        ("owner", True, True),
        ("admin_user", True, True),
        ("coordinator", False, True),
        ("staff_user", False, False),
    ],
)
def test_controls_follow_the_role(client, org, request, who, gear, post):
    html = page(client, request.getfixturevalue(who), org)
    assert ("Edit your page" in html) is gear
    assert ("Add a volunteer day" in html) is post
    assert "Pending logged hours" in html  # every role may look at the table


def test_a_waiting_nonprofit_cannot_post_days_yet(client, org, owner, coordinator):
    org.status = "pending"
    org.save()
    html = page(client, owner, org)
    assert "Add a volunteer day" not in html and "once your organization is approved" in html
    assert "Waiting for approval" in html and "Review your page" in html
    assert "Review your page" not in page(client, coordinator, org)


def test_the_registry_badge_shows_under_the_name(client, org, owner, monkeypatch):
    badge = {"text": "Registered nonprofit (US EIN ending 0001)", "source": "IRS Publication 78"}
    monkeypatch.setattr("apps.orgs.views.registry.badge", lambda _org: badge)
    html = page(client, owner, org)
    assert "Registered nonprofit (US EIN ending 0001)" in html and "IRS Publication 78" in html


@pytest.fixture
def no_plans_page(monkeypatch):
    """Sponsorship plans (D1) may or may not be merged: pin the plan and the page for the test."""
    monkeypatch.setattr(dashboard, "url_if_exists", lambda name, **kwargs: "")
    monkeypatch.setattr(dashboard, "sponsorship_plan", lambda org: "")


def test_a_business_without_a_plan_says_so_and_has_no_dead_buttons(
    client, other_org, stranger, no_plans_page
):
    html = page(client, stranger, other_org)
    assert "No plan yet" in html and "Sponsorship options" not in html
    assert "Business profile" in html and "Invite staff to join us" in html
    assert "Company name" in html and "Country" in html and "Industry" not in html
    assert "Add a volunteer day" not in html and "Sponsor event" not in html


def test_a_business_with_a_plan_shows_it_and_the_options_button(
    client, other_org, stranger, monkeypatch
):
    monkeypatch.setattr(dashboard, "sponsorship_plan", lambda org: "Pro")
    monkeypatch.setattr(dashboard, "url_if_exists", lambda name, **kwargs: "/en/plans/")
    html = page(client, stranger, other_org)
    assert 'class="plan-name">Pro<' in html and "No plan yet" not in html
    assert 'href="/en/plans/"' in html and "Sponsorship options" in html


def test_business_controls_follow_the_role(client, other_org, staff_user, no_plans_page):
    Membership.objects.create(org=other_org, user=staff_user, role="staff")
    html = page(client, staff_user, other_org)
    assert "Business profile" not in html and "Invite staff to join us" not in html
    assert "Edit your page" not in html and "Team" in html


def test_the_plan_hook_is_lazy_and_optional(monkeypatch, other_org):
    monkeypatch.setattr(dashboard.django_apps, "is_installed", lambda name: False)
    assert dashboard.sponsorship_plan(other_org) == ""  # the module is not installed
    monkeypatch.setattr(dashboard.django_apps, "is_installed", lambda name: True)
    for found, name in ((None, ""), (SimpleNamespace(name="Pro"), "Pro")):
        stub = SimpleNamespace(plan_for=lambda org, found=found: found)
        monkeypatch.setattr(dashboard, "import_module", lambda path, stub=stub: stub)
        assert dashboard.sponsorship_plan(other_org) == name


def test_the_other_kind_of_organization_stays_closed(client, org, other_org, owner):
    assert client.get(url("dashboard", other_org)).status_code == 302  # anonymous: sign in first
    client.force_login(owner)  # runs the nonprofit, not the business
    assert client.get(url("dashboard", other_org)).status_code == 404


def count_queries(client, org):
    with CaptureQueriesContext(connection) as queries:
        assert client.get(url("dashboard", org)).status_code == 200
    return len(queries)


def test_a_busy_nonprofit_stays_inside_the_query_budget(client, org, owner, busy):
    client.force_login(owner)
    before = count_queries(client, org)
    now = timezone.now()
    for n in range(6):  # more days, sign-ups and hours must not add reads
        day = make_day(org, title=f"Extra {n}", starts_at=now + timedelta(days=4 + n))
        SignUp.objects.create(event=day, user=busy[n % 4])
        EventCause.objects.create(event=day, cause=causes.choices()[n + 1][0])
        entry(busy[n % 4], org, minutes=30)
    after = count_queries(client, org)
    assert before == after and after <= QUERY_BUDGET, (before, after)


def test_a_business_stays_inside_the_query_budget(client, other_org, stranger):
    client.force_login(stranger)
    assert count_queries(client, other_org) <= QUERY_BUDGET
