"""Self-reported hours access tests (G1b): anonymous people, another person, the owner of the hours, staff and the nonprofit's own team."""

import pytest
from django.contrib import admin
from django.urls import reverse

from apps.accounts import services as accounts
from apps.hours import selfreport, services
from apps.hours.models import HourEntry, SelfReportedHours

from .conftest import FOOD_BANK, claim_for, member_of, yesterday

pytestmark = pytest.mark.usefixtures("us_registry")


def url(name, **kwargs):
    return reverse(f"hours:{name}", kwargs=kwargs)


def noted(user, minutes=90):
    return selfreport.report(user, "US", FOOD_BANK, yesterday(), minutes, "Sorted cans")


def test_anonymous_people_are_sent_to_log_in_and_change_nothing(client, volunteer):
    row = noted(volunteer)
    page = url("self_report", country="US", number=FOOD_BANK)
    response = client.get(page)
    assert response.status_code == 302 and response["Location"].startswith("/en/login/")
    assert page in response["Location"]  # `next` brings the person back to the page
    posted = client.post(page, {"worked_on": yesterday().isoformat(), "minutes": "60"})
    assert posted.status_code == 302 and posted["Location"].startswith("/en/login/")
    for name in ("send_noted", "withdraw_noted"):
        response = client.post(url(name, pk=row.pk))
        assert response.status_code == 302 and response["Location"].startswith("/en/login/")
    row.refresh_from_db()
    assert row.status == "reported" and SelfReportedHours.objects.count() == 1


def test_the_owner_notes_sees_and_withdraws_their_hours(client, volunteer):
    client.force_login(volunteer)
    page = url("self_report", country="US", number=FOOD_BANK)
    assert client.get(page).status_code == 200
    posted = client.post(
        page, {"worked_on": yesterday().isoformat(), "minutes": "90", "description": "Sorted cans"}
    )
    assert posted.status_code == 302 and posted["Location"] == page
    row = SelfReportedHours.objects.get(user=volunteer)
    assert (row.org_name, row.minutes, row.status) == ("Example Food Bank Inc", 90, "reported")
    mine = client.get(url("mine")).content.decode()
    assert (
        "Example Food Bank Inc" in mine
        and "Sorted cans" in mine
        and "counts toward nothing" in mine
    )
    assert client.post(url("withdraw_noted", pk=row.pk)).status_code == 302
    row.refresh_from_db()
    assert row.status == "withdrawn"
    assert "Sorted cans" not in client.get(url("mine")).content.decode()


def test_another_person_cannot_see_send_or_withdraw_them(client, volunteer, second_volunteer):
    row = noted(volunteer)
    client.force_login(second_volunteer)
    assert "Sorted cans" not in client.get(url("mine")).content.decode()
    for name in ("send_noted", "withdraw_noted"):
        assert client.post(url(name, pk=row.pk)).status_code == 404
    row.refresh_from_db()
    assert row.status == "reported" and row.user == volunteer
    assert selfreport.of_user(second_volunteer) == []
    with pytest.raises(selfreport.RuleError):
        selfreport.withdraw(second_volunteer, row)
    with pytest.raises(selfreport.RuleError):
        selfreport.send(second_volunteer, row)


def test_staff_and_the_admin_site_do_not_show_them(client, volunteer, staff_user):
    noted(volunteer)
    assert not admin.site.is_registered(SelfReportedHours)
    client.force_login(staff_user)
    assert "Sorted cans" not in client.get(url("mine")).content.decode()


def test_a_nonprofit_team_sees_nothing_before_the_nonprofit_joins_and_the_volunteer_sends(
    client, org, volunteer, coordinator
):
    row = noted(volunteer)
    claim_for(org)
    client.force_login(coordinator)
    queue = client.get(url("queue", org=org.slug))
    assert queue.status_code == 200 and "Sorted cans" not in queue.content.decode()
    assert services.totals_for_org(org)["waiting"] == 0
    selfreport.send(volunteer, row)
    assert "Sorted cans" in client.get(url("queue", org=org.slug)).content.decode()


def test_the_note_page_is_never_indexed(client, volunteer):
    client.force_login(volunteer)
    response = client.get(url("self_report", country="US", number=FOOD_BANK))
    assert response["X-Robots-Tag"] == "noindex, nofollow"
    assert 'content="noindex, nofollow"' in response.content.decode()


def test_the_download_of_my_data_includes_the_notes_and_deleting_the_account_removes_them(
    volunteer,
):
    noted(volunteer)
    data = accounts.export_data(volunteer)["self_reported_hours"]
    assert data == [
        {
            "nonprofit": "Example Food Bank Inc",
            "register": f"US {FOOD_BANK}",
            "date": yesterday().isoformat(),
            "minutes": 90,
            "description": "Sorted cans",
            "status": "reported",
            "send_on_join": True,
        }
    ]
    volunteer.delete()
    assert SelfReportedHours.objects.count() == 0


def test_a_note_that_was_sent_is_an_ordinary_entry_a_team_member_decides(
    org, volunteer, coordinator
):
    row = noted(volunteer)
    claim_for(org)
    entry = selfreport.send(volunteer, row)
    assert isinstance(entry, HourEntry) and entry.status == "pending" and entry.org == org
    services.decide(member_of(org, coordinator), entry, "verified")
    assert services.totals_for_user(volunteer)["verified"] == 90
