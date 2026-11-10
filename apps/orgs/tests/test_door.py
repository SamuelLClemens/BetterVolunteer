"""What a waiting nonprofit is told (L8a): three steps, and the day staff aim to have answered, counted in working days from the draft file."""

import json
from datetime import date

import pytest
from django.utils import formats

from apps.orgs import door, services
from apps.orgs.models import Organization

from .conftest import DETAILS, url


def made(owner, created, **details):
    """A nonprofit that registered on this date (the registration time is set by the database, so it is moved)."""
    org = services.register(owner, {**DETAILS, **details})
    Organization.objects.filter(pk=org.pk).update(created_at=created)
    org.refresh_from_db()
    return org


# 2035-05-14 is a Monday
@pytest.mark.parametrize(
    ("registered", "country", "target"),
    [
        (date(2035, 5, 14), "US", date(2035, 5, 16)),  # Monday: Tuesday, Wednesday
        (date(2035, 5, 16), "US", date(2035, 5, 18)),  # Wednesday: Thursday, Friday
        (
            date(2035, 5, 16),
            "IL",
            date(2035, 5, 20),
        ),  # Israel's Friday and Saturday do not count: Sunday
        (date(2035, 5, 17), "US", date(2035, 5, 21)),  # Thursday: Friday, then Monday
        (date(2035, 5, 19), "US", date(2035, 5, 22)),  # Saturday: Monday, Tuesday
        (date(2035, 5, 19), "IL", date(2035, 5, 21)),  # Saturday in Israel: Sunday, Monday
        (date(2035, 5, 18), "other", date(2035, 5, 22)),  # Friday elsewhere: Monday, Tuesday
    ],
)
def test_the_target_counts_working_days_by_the_weekend_of_the_country(
    owner, registered, country, target
):
    org = made(owner, f"{registered.isoformat()}T12:00:00+00:00", country=country)
    assert door.waiting(org, today=registered).target == target


def test_it_is_late_only_after_the_target_day(owner):
    org = made(owner, "2035-05-14T12:00:00+00:00", country="US")
    assert door.waiting(org, today=date(2035, 5, 16)).late is False  # on the day itself
    assert door.waiting(org, today=date(2035, 5, 17)).late is True


def test_the_registration_day_is_the_nonprofits_own(owner):
    org = made(
        owner, "2035-05-14T22:30:00+00:00", country="IL"
    )  # already Tuesday morning in Israel
    assert door.waiting(org, today=date(2035, 5, 15)).registered == date(2035, 5, 15)


def test_nothing_is_said_once_decided_or_to_a_business(owner):
    org = made(owner, "2035-05-14T12:00:00+00:00")
    services.review(org, "approved", None)
    assert door.waiting(org) is None
    business = services.register(owner, {**DETAILS, "name": "Corner Cafe", "kind": "business"})
    assert door.waiting(business) is None


def test_a_target_of_zero_says_no_date_and_the_steps_remain(owner, client, tmp_path, monkeypatch):
    path = tmp_path / "door.json"
    data = json.loads(door.SOURCE.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**data, "review_target_working_days": 0}), encoding="utf-8")
    monkeypatch.setattr(door, "SOURCE", path)
    door.config.cache_clear()
    try:
        org = made(owner, "2035-05-14T12:00:00+00:00")
        assert door.waiting(org).target is None and door.waiting(org).late is False
        client.force_login(owner)
        html = client.get(url("dashboard", org)).content.decode()
        assert "What happens next" in html and "We aim to answer" not in html
    finally:
        door.config.cache_clear()


@pytest.mark.parametrize(
    "bad",
    [
        {"review_target_working_days": "2"},
        {"review_target_working_days": -1},
        {"review_target_working_days": 11},
        {"review_target_working_days": True},
        {"weekend": {"IL": [4, 5], "US": [5, 6]}},
        {"weekend": {"IL": [4, 9], "US": [5, 6], "other": [5, 6]}},
        {"weekend": {"IL": [0, 1, 2, 3, 4, 5], "US": [5, 6], "other": [5, 6]}},
    ],
)
def test_a_value_that_is_not_plain_is_an_error_never_a_guess(tmp_path, monkeypatch, bad):
    path = tmp_path / "door.json"
    data = json.loads(door.SOURCE.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**data, **bad}), encoding="utf-8")
    monkeypatch.setattr(door, "SOURCE", path)
    door.config.cache_clear()
    try:
        with pytest.raises(ValueError):
            door.config()
    finally:
        door.config.cache_clear()


def test_the_shipped_file_is_a_draft_that_names_two_days():
    data = json.loads(door.SOURCE.read_text(encoding="utf-8"))
    assert data["_status"] == "DRAFT: founder to confirm"
    assert data["review_target_working_days"] == 2 and door.config().review_days == 2


def test_a_waiting_dashboard_says_what_happens_next_and_when(client, owner):
    org = services.register(owner, DETAILS)
    client.force_login(owner)
    html = client.get(url("dashboard", org)).content.decode()
    target = door.waiting(org).target
    assert "What happens next" in html and "You registered" in html and "We review it" in html
    assert f"We aim to answer by {formats.date_format(target, 'DATE_FORMAT')}." in html
    assert "your page is public and you can post volunteer days, once or every week" in html
    assert "Invite your team while you wait" in html


def test_a_late_registration_says_so_without_promising(client, owner):
    org = made(owner, "2020-01-06T12:00:00+00:00")
    client.force_login(owner)
    html = client.get(url("dashboard", org)).content.decode()
    assert "it is taking longer" in html and "nothing is lost" in html


def test_an_approved_dashboard_has_no_waiting_card(client, owner, org):
    client.force_login(owner)
    assert "What happens next" not in client.get(url("dashboard", org)).content.decode()


def test_only_the_team_sees_it(client, owner, stranger):
    org = services.register(owner, DETAILS)
    client.force_login(stranger)
    assert client.get(url("dashboard", org)).status_code == 404


def test_the_staff_role_does_not_get_the_invite_link(client, owner, staff_user):
    from apps.orgs.models import Membership

    org = services.register(owner, DETAILS)
    Membership.objects.create(org=org, user=staff_user, role="staff")
    client.force_login(staff_user)
    html = client.get(url("dashboard", org)).content.decode()
    assert "What happens next" in html and "Invite your team while you wait" not in html
