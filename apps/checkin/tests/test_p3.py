"""The paper sheet (P3): the printable page, the typing page, who may use it, duplicates and the audit note."""

import pytest
from django.urls import reverse

from apps.checkin.tests.conftest import running_day_for
from apps.hours.models import HourAudit, HourEntry
from apps.levels import services

pytestmark = pytest.mark.django_db


def u(org, day, name="checkin:sheet"):
    return reverse(name, kwargs={"org": org.slug, "pk": day.pk})


def post(client, org, day, lines):
    data = {}
    for i, (who, start, end) in enumerate(lines):
        data.update({f"who{i}": who, f"start{i}": start, f"end{i}": end})
    return client.post(u(org, day, "checkin:sheet_enter"), data)


def test_sheet_lists_names_blank_rows_and_a_qr_without_addresses(
    client, org, coordinator, volunteer
):
    volunteer.display_name = "Vera Voss"
    volunteer.save()
    day = running_day_for(org, volunteer)
    client.force_login(coordinator)
    page = client.get(u(org, day))
    html = page.content.decode()
    assert page.status_code == 200 and "Vera Voss" in html and "<svg" in html and "@" not in html
    assert html.count("<tr>") >= 11  # the heading, one name and ten blank rows


def test_typed_lines_become_verified_hours_with_the_audit_note(client, org, coordinator, volunteer):
    coordinator.display_name = "Cora Team"
    coordinator.save()
    volunteer.display_name = "Vera Voss"
    volunteer.save()
    day = running_day_for(org, volunteer, hours_ago=5)
    day_start = day.starts_at.astimezone(day.tz)
    client.force_login(coordinator)
    start, end = (
        day_start.strftime("%H:%M"),
        (day_start.replace(minute=0) + (day.ends_at - day.starts_at)).strftime("%H:%M"),
    )
    post(client, org, day, [("vera voss", start, end)])
    entry = HourEntry.objects.get(user=volunteer, event=day)
    assert (
        entry.status == "verified" and entry.source == "sheet" and entry.decided_by == coordinator
    )
    note = HourAudit.objects.get(entry=entry, action="verified")
    assert note.actor == coordinator and note.note == "Entered from the paper sheet by Cora Team."


def test_a_card_number_finds_the_person_and_a_duplicate_is_refused(
    client, org, coordinator, volunteer
):
    day = running_day_for(org, volunteer, hours_ago=5)
    number = services.card_for(volunteer).number
    client.force_login(coordinator)
    start = day.starts_at.astimezone(day.tz)
    lines = [
        (number, start.strftime("%H:%M"), (start + (day.ends_at - day.starts_at)).strftime("%H:%M"))
    ]
    post(client, org, day, lines)
    post(client, org, day, lines)
    assert HourEntry.objects.filter(user=volunteer, event=day).count() == 1


def test_someone_who_did_not_join_and_bad_times_are_refused(
    client, org, coordinator, volunteer, second_volunteer
):
    day = running_day_for(org, volunteer)
    client.force_login(coordinator)
    second_volunteer.display_name = "Zed"
    second_volunteer.save()
    post(client, org, day, [("Zed", "09:00", "10:00"), ("Vera", "nine", "ten")])
    assert not HourEntry.objects.exists()


def test_only_deciding_team_members_reach_the_sheet(client, org, volunteer, stranger):
    day = running_day_for(org, volunteer)
    client.force_login(stranger)
    assert client.get(u(org, day)).status_code == 404
    assert client.get(u(org, day, "checkin:sheet_enter")).status_code == 404
    client.force_login(volunteer)
    assert client.get(u(org, day)).status_code == 404
