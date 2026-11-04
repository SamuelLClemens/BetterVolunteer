"""E3a acceptance, the staff view: the admin lists open reports with the item, reason, count and reporter; one action hides an item and settles its reports; another marks reports reviewed, no action; a hide or show form takes a handle or an image number; every change is an add-only line; a report's note is escaped; only staff see a reported image, and only through the admin."""

import pytest

from apps.accounts.models import User
from apps.notify.models import Notice
from apps.safety import hide, reports
from apps.safety.models import HideLine, Report, Resolution

pytestmark = pytest.mark.django_db
LIST, ADD = "/en/admin/safety/report/", "/en/admin/safety/hideline/add/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


@pytest.fixture
def reported(rita, other, public):
    """Two members reported Olive's profile."""
    reports.file(rita, "profile", public.handle, "harassment", "rita says so")
    reports.file(other, "profile", public.handle, "spam")
    return list(Report.objects.order_by("id"))


def act(client, name, rows, url=LIST):
    return client.post(
        url, {"action": name, "_selected_action": [r.pk for r in rows], "index": 0}, follow=True
    )


def test_the_list_shows_open_reports_with_item_reason_count_and_reporter(
    staff_client, reported, public
):
    html = staff_client.get(LIST).content.decode()
    assert f"Profile {public.handle}" in html and "Harassment or threats" in html
    assert "rita@example.com" in html and "Open" in html
    assert html.count(">2<") >= 2  # two reports on this item, shown on each row


def test_hiding_from_a_report_hides_the_item_with_the_reported_reason_and_settles_every_report(
    staff_client, reported, public, owner, staff
):
    act(staff_client, "hide_items", reported[:1])
    assert hide.is_hidden(public)
    line = HideLine.objects.get()
    assert (line.reason, line.by, line.to_hidden) == ("harassment", staff, True)
    assert {x.outcome for x in Resolution.objects.all()} == {
        "hidden"
    } and Resolution.objects.count() == 2
    assert Notice.objects.get(user=owner).kind == "item_hidden"
    assert (
        f"Profile {public.handle}" not in staff_client.get(LIST).content.decode()
    )  # none open now
    assert "Item hidden" in staff_client.get(LIST + "?status=all").content.decode()


def test_an_item_hidden_twice_in_one_go_gets_one_line(staff_client, reported):
    act(staff_client, "hide_items", reported)
    assert HideLine.objects.count() == 1


def test_a_report_can_be_marked_reviewed_with_no_action_who_and_when_kept(
    staff_client, reported, public, staff
):
    act(staff_client, "reviewed_no_action", reported[:1])
    done = Resolution.objects.get()
    assert (done.report, done.outcome, done.by) == (reported[0], "no_action", staff) and done.at
    assert not hide.is_hidden(public)
    assert "Reviewed, no action" in staff_client.get(LIST + "?status=no_action").content.decode()


def test_a_note_is_escaped_in_the_admin(staff_client, rita, public):
    reports.file(rita, "profile", public.handle, "spam", "<script>alert(1)</script>")
    row = Report.objects.get()
    html = staff_client.get(f"{LIST}{row.pk}/change/").content.decode()
    assert "<script>alert(1)" not in html and "&lt;script&gt;alert(1)" in html
    assert "rita@example.com" in html  # staff see who reported


def test_a_report_cannot_be_edited_or_deleted_in_the_admin(staff_client, reported):
    url = f"{LIST}{reported[0].pk}/"
    assert staff_client.post(url + "change/", {"reason": "other"}).status_code in (200, 403)
    assert staff_client.post(url + "delete/", {"post": "yes"}).status_code == 403
    assert Report.objects.get(pk=reported[0].pk).reason == "harassment"


def test_the_form_hides_a_profile_by_handle_then_shows_it_again_each_with_a_line(
    staff_client, public, owner, staff
):
    form = {
        "kind": "profile",
        "target": public.handle.upper(),
        "action": "hide",
        "reason": "spam",
        "note": "n",
    }
    assert staff_client.post(ADD, form).status_code == 302
    assert hide.is_hidden(public)
    form |= {"action": "show", "reason": "mistake"}
    assert staff_client.post(ADD, form).status_code == 302
    assert not hide.is_hidden(public)
    lines = list(HideLine.objects.order_by("id").values_list("from_hidden", "to_hidden", "reason"))
    assert lines == [(False, True, "spam"), (True, False, "mistake")]
    assert list(
        Notice.objects.filter(user=owner).order_by("id").values_list("kind", flat=True)
    ) == [
        "item_hidden",
        "item_shown",
    ]


def test_the_form_hides_an_image_by_number(staff_client, stored, owner):
    form = {
        "kind": "image",
        "target": str(stored.pk),
        "action": "hide",
        "reason": "explicit",
        "note": "",
    }
    assert staff_client.post(ADD, form).status_code == 302
    assert hide.is_hidden(stored)
    assert Notice.objects.get(user=owner).facts == {"what": "photo", "reason": "explicit"}


@pytest.mark.parametrize(
    "form",
    [
        {"kind": "profile", "target": "nobodyhere", "action": "hide", "reason": "spam"},
        {"kind": "profile", "target": "{handle}", "action": "hide", "reason": "mistake"},
        {"kind": "profile", "target": "{handle}", "action": "show", "reason": "spam"},
        {"kind": "image", "target": "99999", "action": "hide", "reason": "spam"},
        {"kind": "image", "target": "abc", "action": "hide", "reason": "spam"},
    ],
)
def test_the_form_refuses_what_it_cannot_do_and_adds_nothing(staff_client, public, form):
    form = {k: v.format(handle=public.handle) for k, v in form.items()} | {"note": ""}
    assert staff_client.post(ADD, form).status_code == 200
    assert not HideLine.objects.exists()


def test_the_history_is_add_only(staff_client, public, hide_it):
    line = hide_it(public)
    url = f"/en/admin/safety/hideline/{line.pk}/"
    assert staff_client.get(url + "change/").status_code == 200
    assert staff_client.post(url + "delete/", {"post": "yes"}).status_code == 403
    assert "Hidden now" in staff_client.get("/en/admin/safety/hideline/").content.decode()
    assert (
        staff_client.get("/en/admin/safety/hideline/?now=hidden").content.decode().count("Hidden")
        >= 2
    )


def test_only_staff_may_use_any_of_it(client, rita, public, reported):
    assert client.get(LIST).status_code == 302  # a visitor goes to the admin login
    client.force_login(rita)
    assert client.get(LIST).status_code == 302  # a member is not staff
    assert client.post(ADD, {"kind": "profile", "target": public.handle}).status_code == 302
    helper = User.objects.create_user("hal@example.com", is_staff=True)  # staff with no permission
    client.force_login(helper)
    assert client.get(LIST).status_code == 403
    assert not HideLine.objects.exists()


# --- the reported image ----------------------------------------------------------------------------


def test_staff_see_a_reported_image_in_the_admin_and_nobody_else_does(
    client, staff_client, staff, rita, owner, stored
):
    row = Report.objects.create(reporter=rita, kind="image", image=stored, reason="explicit")
    url = f"{LIST}{row.pk}/image/"
    response = staff_client.get(url)
    assert response.status_code == 200 and response["Content-Type"] == "image/jpeg"
    assert "no-store" in response["Cache-Control"] and "private" in response["Cache-Control"]
    assert f"{LIST}{row.pk}/image/" in staff_client.get(f"{LIST}{row.pk}/change/").content.decode()
    staff_client.logout()
    assert staff_client.get(url).status_code == 302
    client.force_login(rita)
    assert client.get(url).status_code == 302


def test_staff_cannot_open_an_image_nobody_reported_or_a_profile_report_as_a_picture(
    staff_client, rita, public, stored
):
    about_profile = Report.objects.create(
        reporter=rita, kind="profile", profile=public, reason="spam"
    )
    assert staff_client.get(f"{LIST}{about_profile.pk}/image/").status_code == 404
    from django.urls import reverse

    assert staff_client.get(reverse("media:image", kwargs={"key": stored.key})).status_code == 404
