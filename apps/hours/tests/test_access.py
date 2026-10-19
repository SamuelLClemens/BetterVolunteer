"""Hours page access tests: anonymous people, other organizations, businesses, staff and the team, on every page."""

import pytest
from django.urls import reverse

from apps.hours import services
from apps.hours.models import HourEntry

from .conftest import log_hours


@pytest.fixture
def entry(org, volunteer):
    return log_hours(volunteer, org)


def url(name, organization=None, **kwargs):
    if organization is not None:
        kwargs["org"] = organization.slug
    return reverse(f"hours:{name}", kwargs=kwargs)


def decide(client, organization, entry, **data):
    return client.post(url("review", organization, pk=entry.pk), data)


def test_anonymous_people_are_sent_to_log_in_on_every_page(client, org, entry):
    pages = [url("mine"), url("new"), url("queue", org), url("review", org, pk=entry.pk)]
    for page in pages:
        response = client.get(page)
        assert response.status_code == 302 and response["Location"].startswith("/en/login/")
    for page in (url("withdraw", pk=entry.pk), url("review", org, pk=entry.pk)):
        response = client.post(page)
        assert response.status_code == 302 and response["Location"].startswith("/en/login/")
    entry.refresh_from_db()
    assert entry.status == "pending"


def test_a_volunteer_who_is_not_on_the_team_finds_no_queue(client, org, entry, volunteer):
    client.force_login(volunteer)
    assert client.get(url("queue", org)).status_code == 404
    assert client.get(url("review", org, pk=entry.pk)).status_code == 404
    assert decide(client, org, entry, action="verify").status_code == 404
    entry.refresh_from_db()
    assert entry.status == "pending"


def test_another_organizations_team_finds_nothing_and_decides_nothing(client, org, rival, entry):
    client.force_login(rival.memberships.get(role="owner").user)
    assert client.get(url("queue", org)).status_code == 404
    assert client.get(url("review", org, pk=entry.pk)).status_code == 404
    assert decide(client, org, entry, action="verify").status_code == 404
    # their own queue never shows another organization's hours, and its entry numbers do not open
    assert entry.user.display_name not in client.get(url("queue", rival)).content.decode()
    assert client.get(url("review", rival, pk=entry.pk)).status_code == 404
    assert decide(client, rival, entry, action="verify").status_code == 404
    entry.refresh_from_db()
    assert entry.status == "pending"


def test_a_business_has_no_hours_pages(client, other_org, stranger):
    client.force_login(stranger)  # owner of the business
    assert client.get(url("queue", other_org)).status_code == 404


@pytest.mark.parametrize("person", ["owner", "admin_user", "coordinator", "staff_user"])
def test_every_role_on_the_team_sees_the_queue_and_the_entry(client, org, entry, request, person):
    client.force_login(request.getfixturevalue(person))
    assert client.get(url("queue", org)).status_code == 200
    page = client.get(url("review", org, pk=entry.pk))
    assert page.status_code == 200 and "no-store" in page["Cache-Control"]


def test_staff_look_but_cannot_decide(client, org, entry, staff_user):
    client.force_login(staff_user)
    queue = client.get(url("queue", org)).content.decode()
    assert "Only owners, admins and coordinators can verify hours." in queue
    assert 'name="action" value="verify"' not in queue
    assert decide(client, org, entry, action="verify").status_code == 403
    entry.refresh_from_db()
    assert entry.status == "pending"


@pytest.mark.parametrize("person", ["owner", "admin_user", "coordinator"])
def test_owners_admins_and_coordinators_verify_from_the_queue(client, org, entry, request, person):
    team = request.getfixturevalue(person)
    client.force_login(team)
    queue = client.get(url("queue", org)).content.decode()
    assert 'name="action" value="verify"' in queue
    response = decide(client, org, entry, action="verify")
    assert response.status_code == 302 and response["Location"] == url("queue", org)
    entry.refresh_from_db()
    assert (entry.status, entry.decided_by) == ("verified", team)


def test_declining_through_the_page_needs_a_reason(client, org, entry, coordinator):
    client.force_login(coordinator)
    assert decide(client, org, entry, action="decline", note="").status_code == 302
    entry.refresh_from_db()
    assert entry.status == "pending"  # refused, with a message, nothing changed
    decide(client, org, entry, action="decline", note="Not on our roster")
    entry.refresh_from_db()
    assert (entry.status, entry.decision_note) == ("declined", "Not on our roster")


def test_an_unknown_action_changes_nothing(client, org, entry, coordinator):
    client.force_login(coordinator)
    decide(client, org, entry, action="approve-everything")
    decide(client, org, entry)
    entry.refresh_from_db()
    assert entry.status == "pending"


def test_a_team_member_cannot_decide_their_own_hours_even_as_owner(client, org, owner):
    own = log_hours(owner, org)
    client.force_login(owner)
    page = client.get(url("review", org, pk=own.pk)).content.decode()
    assert "Another team member must decide them." in page
    assert 'name="action" value="verify"' not in page
    decide(client, org, own, action="verify")
    own.refresh_from_db()
    assert own.status == "pending"


def test_only_the_volunteer_withdraws_their_hours(client, org, entry, volunteer, second_volunteer):
    client.force_login(second_volunteer)
    assert client.post(url("withdraw", pk=entry.pk)).status_code == 404
    client.force_login(volunteer)
    assert client.get(url("withdraw", pk=entry.pk)).status_code == 405  # a link cannot withdraw
    assert client.post(url("withdraw", pk=entry.pk)).status_code == 302
    entry.refresh_from_db()
    assert entry.status == "withdrawn"


def test_the_volunteers_page_shows_only_their_own_hours(client, org, entry, second_volunteer):
    log_hours(second_volunteer, org, minutes=45, description="Sorted donations")
    client.force_login(second_volunteer)
    page = client.get(url("mine")).content.decode()
    assert "Sorted donations" in page and "Packed boxes" not in page


def test_the_admin_lists_entries_but_cannot_change_them(client, django_user_model, entry):
    client.force_login(django_user_model.objects.create_superuser("root@example.com"))
    assert client.get(reverse("admin:hours_hourentry_changelist")).status_code == 200
    assert client.get(reverse("admin:hours_hourentry_add")).status_code == 403
    change = reverse("admin:hours_hourentry_change", args=[entry.pk])
    assert client.post(change, {"status": "verified"}).status_code == 403
    delete = reverse("admin:hours_hourentry_delete", args=[entry.pk])
    assert client.post(delete, {"post": "yes"}).status_code == 403
    assert HourEntry.objects.get(pk=entry.pk).status == "pending"
    assert services.totals_for_user(entry.user)["verified"] is None
