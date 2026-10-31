"""Hours page tests: logging by hand and for a day joined, the queue and review pages, the totals on home and the dashboard, and right-to-left layout."""

import json
import re
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services as accounts
from apps.hours import services
from apps.hours.models import HourEntry

from .conftest import log_hours, member_of, yesterday


def form(org=None, **fields):
    data = {
        "worked_on": yesterday().isoformat(),
        "start": "09:00",
        "end": "10:30",
        "description": "Packed boxes",
    }
    if org is not None:
        data["org"] = org.pk
    return {**data, **fields}


def test_logging_by_hand_creates_waiting_hours(client, org, volunteer):
    client.force_login(volunteer)
    assert client.get(reverse("hours:new")).status_code == 200
    response = client.post(reverse("hours:new"), form(org), follow=True)
    assert response.redirect_chain[-1][0] == reverse("hours:mine")
    entry = HourEntry.objects.get()
    assert (entry.user, entry.org, entry.minutes, entry.status) == (volunteer, org, 90, "pending")
    page = response.content.decode()
    assert "Packed boxes" in page and "Withdraw these hours" in page
    assert "They count once the organization verifies them." in page


def test_the_form_explains_each_mistake_in_place(client, org, volunteer, other_org):
    client.force_login(volunteer)
    future = (timezone.now().date() + timedelta(days=5)).isoformat()
    page = client.post(reverse("hours:new"), form(org, worked_on=future)).content.decode()
    assert "Hours can only be logged for days that have started." in page
    page = client.post(reverse("hours:new"), form(other_org)).content.decode()
    assert "Select a valid choice" in page  # a business is not on the list
    page = client.post(reverse("hours:new"), form(org, start="09:07")).content.decode()
    assert "Select a valid choice" in page
    assert not HourEntry.objects.exists()


def test_hours_for_a_day_joined_fix_the_organization_and_the_date(
    client, org, morning_day, volunteer
):
    client.force_login(volunteer)
    page = client.get(f"{reverse('hours:new')}?day={morning_day.pk}").content.decode()
    assert morning_day.title in page and 'name="org"' not in page
    assert f'value="{morning_day.local_start.date().isoformat()}"' in page
    start, end = re.findall(r'<option value="(\d\d:\d\d)" selected>', page)
    assert (start, end) == ("09:00", "12:00")  # the day's own start, rounded down, and its length
    client.post(
        reverse("hours:new"),
        form(
            None,
            start=start,
            end=end,
            worked_on=morning_day.local_start.date().isoformat(),
            day=morning_day.pk,
        ),
    )
    entry = HourEntry.objects.get()
    assert (entry.org, entry.event, entry.minutes) == (org, morning_day, 180)


def test_a_day_the_person_did_not_join_is_not_found(client, org, held_day, second_volunteer):
    client.force_login(second_volunteer)
    assert client.get(f"{reverse('hours:new')}?day={held_day.pk}").status_code == 404
    assert client.get(f"{reverse('hours:new')}?day=abc").status_code == 404
    assert client.post(reverse("hours:new"), form(None, day=held_day.pk)).status_code == 404


def test_my_hours_leads_with_what_counts_and_what_is_waiting(
    client, org, held_day, volunteer, coordinator
):
    verified = log_hours(volunteer, org, minutes=150)
    services.decide(member_of(org, coordinator), verified, "verified")
    log_hours(volunteer, org, minutes=45)
    client.force_login(volunteer)
    page = client.get(reverse("hours:mine")).content.decode()
    assert "2 h 30 min" in page and "45 min" in page  # verified and waiting totals
    assert "Volunteer days waiting for your hours" in page and held_day.title in page
    assert "Verified by" not in page and "by Cora on" in page  # who verified is named


def test_a_new_volunteer_sees_the_next_step_not_an_empty_list(client, volunteer):
    client.force_login(volunteer)
    page = client.get(reverse("hours:mine")).content.decode()
    assert "No hours yet" in page and reverse("events:list") in page


def test_the_declined_reason_reaches_the_volunteer(client, org, volunteer, coordinator):
    entry = log_hours(volunteer, org)
    services.decide(member_of(org, coordinator), entry, "declined", "Wrong date")
    client.force_login(volunteer)
    page = client.get(reverse("hours:mine")).content.decode()
    assert "Not counted" in page and "Cora wrote: Wrong date" in page


def test_the_queue_names_volunteers_never_their_email_addresses(
    client, org, volunteer, coordinator
):
    log_hours(volunteer, org)
    client.force_login(coordinator)
    page = client.get(reverse("hours:queue", kwargs={"org": org.slug})).content.decode()
    assert "Vera" in page and "vera@example.com" not in page
    assert "Submitted just now" in page and 'value="verify"' in page


def test_overdue_hours_come_first_and_the_queue_remembers_decisions(
    client, org, volunteer, second_volunteer, coordinator
):
    old = log_hours(volunteer, org, minutes=30)
    HourEntry.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=9))
    done = log_hours(second_volunteer, org)
    services.decide(member_of(org, coordinator), done, "verified")
    client.force_login(coordinator)
    page = client.get(reverse("hours:queue", kwargs={"org": org.slug})).content.decode()
    assert "Overdue" in page and "Recently decided" in page
    assert page.index("Overdue") < page.index("Recently decided")
    assert "by Cora on" in page
    assert (
        "Waiting for 1\xa0week" in page
    )  # the largest unit only (timesince joins number and unit with a no-break space)


def test_an_empty_queue_names_the_next_step(client, org, coordinator):
    client.force_login(coordinator)
    page = client.get(reverse("hours:queue", kwargs={"org": org.slug})).content.decode()
    assert (
        "Nothing is waiting" in page and reverse("events:manage", kwargs={"org": org.slug}) in page
    )


def test_verified_hours_update_member_home_and_the_dashboard(
    client, org, volunteer, coordinator, owner
):
    entry = log_hours(volunteer, org, minutes=135)
    client.force_login(volunteer)
    assert 'class="home-figure">0<' in client.get(reverse("home:index")).content.decode()
    client.force_login(owner)
    board = client.get(reverse("orgs:dashboard", kwargs={"org": org.slug})).content.decode()
    assert 'class="btn-count">1<' in board
    services.decide(member_of(org, coordinator), entry, "verified")
    client.force_login(volunteer)
    assert "2 h 15 min</bdi> verified" in client.get(reverse("home:index")).content.decode()
    client.force_login(owner)
    board = client.get(reverse("orgs:dashboard", kwargs={"org": org.slug})).content.decode()
    assert 'class="home-figure">2.25<' in board and "2 h 15 min</bdi> ·" in board
    assert 'class="btn-count">0<' in board


@pytest.mark.parametrize("path", ["/he/hours/", "/he/hours/new/"])
def test_the_member_pages_lay_out_right_to_left(client, volunteer, path):
    client.force_login(volunteer)
    assert 'dir="rtl"' in client.get(path).content.decode()


def test_the_organization_pages_lay_out_right_to_left(client, org, volunteer, coordinator):
    entry = log_hours(volunteer, org)
    client.force_login(coordinator)
    for path in (f"/he/o/{org.slug}/manage/verify/", f"/he/o/{org.slug}/manage/verify/{entry.pk}/"):
        assert 'dir="rtl"' in client.get(path).content.decode()


def test_the_data_export_includes_hours(org, volunteer, coordinator):
    entry = log_hours(volunteer, org)
    services.decide(member_of(org, coordinator), entry, "verified")
    data = json.loads(json.dumps(accounts.export_data(volunteer)))
    assert data["hours"][0]["status"] == "verified" and data["hours"][0]["minutes"] == 60


def test_deleting_a_volunteer_removes_their_hours_and_trail(org, volunteer, coordinator):
    entry = log_hours(volunteer, org)
    services.decide(member_of(org, coordinator), entry, "verified")
    volunteer.delete()
    assert not HourEntry.objects.exists()
    assert services.totals_for_org(org)["verified"] is None


def test_a_deleted_verifier_leaves_the_hours_verified_without_a_name(
    client, org, volunteer, coordinator
):
    entry = log_hours(volunteer, org)
    services.decide(member_of(org, coordinator), entry, "verified")
    coordinator.delete()
    entry.refresh_from_db()
    assert (entry.status, entry.decided_by) == ("verified", None)
    client.force_login(volunteer)
    assert "by A team member on" in client.get(reverse("hours:mine")).content.decode()
