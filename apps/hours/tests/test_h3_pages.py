"""H3 page tests, edit with history: who can open an entry's page, edit it or ask to correct it, what the volunteer and the team see, and that the totals follow the verified values."""

import pytest
from django.urls import reverse

from apps.hours import edits, services
from apps.hours.models import HourEntry

from .conftest import log_hours, member_of, yesterday


def url(name, **kwargs):
    return reverse(f"hours:{name}", kwargs=kwargs)


def review(org, entry):
    return reverse("hours:review", kwargs={"org": org.slug, "pk": entry.pk})


@pytest.fixture
def waiting(org, volunteer):
    return log_hours(volunteer, org, minutes=60)


@pytest.fixture
def standing(org, volunteer, coordinator):
    entry = log_hours(volunteer, org, minutes=180)
    services.decide(member_of(org, coordinator), entry, "verified")
    entry.refresh_from_db()
    return entry


@pytest.mark.parametrize("name", ["detail", "edit", "correct"])
def test_anonymous_people_are_sent_to_log_in(client, waiting, name):
    responses = [client.get(url(name, pk=waiting.pk))]
    if name != "detail":  # the entry's page only reads
        responses.append(client.post(url(name, pk=waiting.pk)))
    for response in responses:
        assert response.status_code == 302 and response["Location"].startswith("/en/login/")


@pytest.mark.parametrize("name", ["detail", "edit", "correct"])
@pytest.mark.parametrize(
    "who", ["second_volunteer", "coordinator", "owner", "staff_user", "stranger"]
)
def test_only_the_volunteer_opens_their_entry(request, client, waiting, name, who):
    client.force_login(request.getfixturevalue(who))
    assert client.get(url(name, pk=waiting.pk)).status_code == 404
    if name != "detail":
        data = {
            "org": waiting.org_id,
            "worked_on": yesterday().isoformat(),
            "start": "09:00",
            "end": "12:00",
        }
        assert client.post(url(name, pk=waiting.pk), data).status_code == 404
    waiting.refresh_from_db()
    assert waiting.minutes == 60 and waiting.trail.count() == 1


def test_the_page_shows_the_whole_trail_with_old_and_new_values(client, volunteer, waiting):
    edits.edit(volunteer, waiting, yesterday(), 120, "Packed boxes")
    client.force_login(volunteer)
    page = client.get(url("detail", pk=waiting.pk)).content.decode()
    assert "Length: was 1 h, now 2 h" in page and "Submitted" in page and "Edited" in page
    assert url("edit", pk=waiting.pk) in page and url("withdraw", pk=waiting.pk) in page
    assert url("correct", pk=waiting.pk) not in page


def test_editing_a_waiting_entry_through_the_form(client, volunteer, waiting):
    client.force_login(volunteer)
    form = client.get(url("edit", pk=waiting.pk))
    assert (
        form.status_code == 200
        and 'value="Packed boxes"' in form.content.decode()
        or "Packed boxes" in form.content.decode()
    )
    data = {
        "org": waiting.org_id,
        "worked_on": yesterday().isoformat(),
        "start": "09:00",
        "end": "11:00",
        "description": "Packed boxes",
    }
    response = client.post(url("edit", pk=waiting.pk), data)
    assert response.status_code == 302 and response["Location"] == url("detail", pk=waiting.pk)
    waiting.refresh_from_db()
    assert (waiting.minutes, waiting.status, HourEntry.objects.count()) == (120, "pending", 1)
    assert waiting.local_times is not None


def test_an_edit_the_rules_refuse_shows_the_reason_and_changes_nothing(client, volunteer, waiting):
    client.force_login(volunteer)
    data = {
        "org": waiting.org_id,
        "worked_on": yesterday().isoformat(),
        "start": "09:00",
        "end": "09:00",
        "description": "",
    }
    response = client.post(url("edit", pk=waiting.pk), data)
    assert response.status_code == 200 and "at most 12 h" in response.content.decode()
    waiting.refresh_from_db()
    assert waiting.minutes == 60 and waiting.trail.count() == 1


def test_a_verified_entry_is_corrected_through_the_form(
    client, volunteer, coordinator, org, standing
):
    client.force_login(volunteer)
    assert (
        url("correct", pk=standing.pk) in client.get(url("detail", pk=standing.pk)).content.decode()
    )
    assert client.get(url("correct", pk=standing.pk)).status_code == 200
    data = {
        "org": org.pk,
        "worked_on": yesterday().isoformat(),
        "start": "09:00",
        "end": "13:00",
        "description": "Packed boxes",
    }
    response = client.post(url("correct", pk=standing.pk), data)
    new = HourEntry.objects.get(corrects=standing)
    assert response.status_code == 302 and response["Location"] == url("detail", pk=new.pk)
    assert (
        services.totals_for_user(volunteer)["verified"] == 180
    )  # unchanged until the team decides
    mine = client.get(url("mine")).content.decode()
    assert (
        "A correction is waiting for the team" in mine and "Asks to correct your hours of" in mine
    )
    assert url("correct", pk=standing.pk) not in mine
    page = client.get(url("detail", pk=standing.pk)).content.decode()
    assert "A correction of these hours is waiting" in page and url("detail", pk=new.pk) in page
    assert url("correct", pk=standing.pk) not in page


def test_a_waiting_entry_cannot_be_corrected_nor_a_verified_one_edited(
    client, volunteer, waiting, standing
):
    client.force_login(volunteer)
    for name, entry in (("correct", waiting), ("edit", standing)):
        response = client.get(url(name, pk=entry.pk))
        assert response.status_code == 302 and response["Location"] == url("detail", pk=entry.pk)
        data = {
            "org": entry.org_id,
            "worked_on": yesterday().isoformat(),
            "start": "09:00",
            "end": "14:00",
        }
        assert client.post(url(name, pk=entry.pk), data).status_code == 302
    waiting.refresh_from_db()
    standing.refresh_from_db()
    assert (waiting.minutes, standing.minutes, HourEntry.objects.count()) == (60, 180, 2)


def test_the_team_sees_the_old_and_new_values_and_the_totals_follow_the_decision(
    client, volunteer, coordinator, org, standing
):
    new = edits.ask_to_correct(volunteer, standing, yesterday(), 240, "Packed boxes")
    client.force_login(coordinator)
    queue = client.get(reverse("hours:queue", kwargs={"org": org.slug})).content.decode()
    assert "Asks to correct verified hours" in queue
    page = client.get(review(org, new)).content.decode()
    assert "Verified now" in page and "Asked for" in page and "3 h" in page and "4 h" in page
    assert review(org, standing) in page
    response = client.post(review(org, new), {"action": "verify"})
    assert response.status_code == 302
    standing.refresh_from_db()
    assert standing.status == "corrected" and services.totals_for_user(volunteer)["verified"] == 240
    client.force_login(volunteer)
    mine = client.get(url("mine")).content.decode()
    assert "Corrected" in mine and "Not counted" in mine
    assert (
        "Replaced by the corrected hours."
        in client.get(url("detail", pk=standing.pk)).content.decode()
    )
