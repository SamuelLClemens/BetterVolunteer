"""E3a acceptance, accounts: deleting an account does not crash on its reports and hides and keeps no personal text; a deleted reporter's reports stay with the link cleared; the data export holds a member's own reports and the hide history of their own items, never anyone else's."""

import pytest

from apps.accounts import services as accounts
from apps.safety import hide, reports
from apps.safety.models import HideLine, Report, ReportDay

pytestmark = pytest.mark.django_db


@pytest.fixture
def story(rita, public, stored, staff, open_rule):
    """Rita reported Olive's profile and image; Sam hid both with a note of their own."""
    reports.file(rita, "profile", public.handle, "harassment", "rita names olive")
    reports.file(rita, "image", stored.key, "explicit", "rita says photo")
    hide.set_hidden(public, True, "harassment", staff, "sam names olive")
    hide.set_hidden(stored, True, "explicit", staff, "sam on the photo")


def test_deleting_the_owner_keeps_reports_and_hides_without_personal_data(
    owner, public, stored, story, rita
):
    owner.delete()
    assert Report.objects.count() == 2 and HideLine.objects.count() == 2
    for row in list(Report.objects.all()) + list(HideLine.objects.all()):
        assert row.profile_id is None and row.image_id is None and row.note == ""
        assert row.kind in ("profile", "image") and row.reason
    assert {r.reporter_id for r in Report.objects.all()} == {rita.pk}


def test_a_deleted_reporters_reports_stay_with_the_link_cleared(rita, public, story, owner):
    rita.delete()
    rows = list(Report.objects.all())
    assert len(rows) == 2 and all(r.reporter_id is None for r in rows)
    assert {r.profile_id for r in rows} == {public.pk, None}
    assert not ReportDay.objects.exists() and hide.is_hidden(public)


def test_a_deleted_staff_member_leaves_the_lines(staff, public, story):
    staff.delete()
    assert HideLine.objects.count() == 2 and all(x.by_id is None for x in HideLine.objects.all())
    assert hide.is_hidden(public)


def test_the_export_holds_the_members_own_reports_and_nothing_of_anyone_elses(
    rita, owner, other, public, story
):
    mine = accounts.export_data(rita)["safety"]
    assert mine["hidden_or_shown"] == []
    assert {r["about"] for r in mine["reports_made"]} == {"profile", "image"}
    profile_report = next(r for r in mine["reports_made"] if r["about"] == "profile")
    assert (
        profile_report["note"] == "rita names olive"
        and profile_report["profile_handle"] == public.handle
    )
    assert profile_report["reason_words"] == "Harassment or threats"
    assert accounts.export_data(other)["safety"] == {"reports_made": [], "hidden_or_shown": []}


def test_the_owners_export_has_the_hide_history_but_no_reporter_note_or_staff_member(
    owner, public, story
):
    data = accounts.export_data(owner)["safety"]
    assert data["reports_made"] == []
    assert [(x["about"], x["now"], x["reason"]) for x in data["hidden_or_shown"]] == [
        ("profile", "hidden", "harassment"),
        ("image", "hidden", "explicit"),
    ]
    text = str(data)
    for secret in ("rita", "sam", "staff", "olive"):
        assert secret not in text.lower().replace("olive@", "")
    assert data["hidden_or_shown"][1]["image_use"] == "photo"


def test_the_export_through_the_page_has_the_safety_part(client, rita, owner, story):
    client.force_login(rita)
    assert "reports_made" in client.get("/en/settings/export/").json()["safety"]
