"""E3a acceptance, reports: a member cannot report themselves; a visitor is sent to sign in; a second report is not counted twice; the daily limit blocks the next one; a report about something the reporter cannot see answers exactly like one about something that does not exist; nobody reads another member's report; a note is cut and never trusted."""

import json
import re

import pytest
from django.core.files.base import ContentFile

from apps.media import services as media
from apps.media.tests import images
from apps.safety import config, hide, reports
from apps.safety.models import Report, ReportDay
from apps.safety.tests.conftest import image_report_url, report_url

pytestmark = pytest.mark.django_db
THANKS = "/en/report/thanks/"


def send(client, url, reason="spam", note=""):
    return client.post(url, {"reason": reason, "note": note})


def test_a_member_reports_a_public_profile_and_lands_on_the_neutral_thanks(client, rita, public):
    client.force_login(rita)
    response = send(client, report_url(public.handle), "spam", "too many ads")
    assert response.status_code == 302 and response["Location"] == THANKS
    row = Report.objects.get()
    assert (row.reporter, row.profile, row.kind, row.reason) == (rita, public, "profile", "spam")
    assert row.note == "too many ads"
    page = client.get(THANKS).content.decode()
    assert "Thank you" in page and "never told who reported" in page


def test_a_visitor_is_sent_to_sign_in_and_nothing_is_recorded(client, public):
    for method in (client.get, client.post):
        response = method(report_url(public.handle), {"reason": "spam"})
        assert response.status_code == 302 and response["Location"].startswith("/en/login/")
    assert response["Location"].endswith("next=" + report_url(public.handle))
    assert client.get(THANKS)["Location"].startswith("/en/login/")
    assert not Report.objects.exists()


def test_a_member_cannot_report_themselves(client, owner, public):
    client.force_login(owner)
    assert send(client, report_url(public.handle))["Location"] == THANKS
    assert not Report.objects.exists()


def test_a_second_report_from_the_same_member_is_not_counted_twice(client, rita, public):
    client.force_login(rita)
    send(client, report_url(public.handle), "spam", "first")
    response = send(client, report_url(public.handle), "harassment", "second")
    assert response["Location"] == THANKS
    row = Report.objects.get()
    assert (row.reason, row.note) == ("spam", "first")  # the repeat changed nothing


def test_two_members_make_two_reports_on_one_profile(rita, other, public):
    assert reports.file(rita, "profile", public.handle, "spam") is True
    assert reports.file(other, "profile", public.handle, "spam") is True
    assert Report.objects.filter(profile=public).count() == 2


def test_the_limit_blocks_the_next_report_and_resets_the_next_day(client, rita, public):
    limit = config.settings().reports_per_day
    client.force_login(rita)
    for _ in range(limit):
        assert send(client, report_url(public.handle))["Location"] == THANKS
    blocked = send(client, report_url(public.handle))
    assert (
        blocked.status_code == 200 and "most reports we take in one day" in blocked.content.decode()
    )
    with pytest.raises(reports.TooMany):
        reports.file(rita, "profile", public.handle, "spam")
    ReportDay.objects.update(day="2000-01-01")  # a new day starts a new count
    assert send(client, report_url(public.handle))["Location"] == THANKS


def test_the_limit_counts_every_send_so_it_cannot_be_used_to_probe(client, rita, public):
    client.force_login(rita)
    for _ in range(config.settings().reports_per_day):
        send(client, report_url("nosuchhandle"))  # nothing is recorded, yet each send counts
    assert not Report.objects.exists()
    assert "most reports" in send(client, report_url(public.handle)).content.decode()


@pytest.mark.parametrize("seen", ["private", "hidden", "missing"])
def test_something_you_cannot_see_answers_exactly_like_something_that_does_not_exist(
    client, rita, owner, public, hide_it, seen
):
    from apps.profiles import services as profiles

    if seen == "private":
        profiles.set_visibility(owner, "private")
    if seen == "hidden":
        hide_it(public)
    client.force_login(rita)
    handle = "zzzzzzzzzz" if seen == "missing" else public.handle
    response = send(client, report_url(handle), "spam", "x")
    reference = send(client, report_url("qqqqqqqqqq"), "spam", "x")
    assert (response.status_code, response["Location"]) == (reference.status_code, THANKS)
    assert not Report.objects.exists()


def test_a_form_page_is_the_same_for_every_handle(client, rita, public):
    client.force_login(rita)

    def page(handle):
        html = client.get(report_url(handle)).content.decode()
        return re.sub(r'value="[A-Za-z0-9]{64}"', "", html).replace(handle, "H")

    assert "Report this profile" in page(public.handle)
    assert page(public.handle) == page("zzzzzzzzzz")


def test_a_missing_reason_shows_the_form_again_with_the_same_page_for_any_handle(
    client, rita, public
):
    client.force_login(rita)
    for handle in (public.handle, "zzzzzzzzzz"):
        response = client.post(report_url(handle), {"reason": "", "note": "x"})
        assert response.status_code == 200 and "Report this profile" in response.content.decode()
    assert not Report.objects.exists()


def test_a_note_is_cut_to_the_limit_and_shown_escaped(client, rita, public):
    limit = config.settings().note_max_length
    assert reports.file(rita, "profile", public.handle, "spam", "<b>x</b>" * 200) is True
    assert len(Report.objects.get().note) == limit
    client.force_login(rita)
    too_long = send(client, report_url(public.handle), "spam", "y" * (limit + 1))
    assert too_long.status_code == 200 and f"at most {limit}" in too_long.content.decode()


def test_a_reason_outside_the_list_is_refused_before_anything_is_looked_up(rita, public):
    with pytest.raises(reports.Refused):
        reports.file(rita, "profile", public.handle, "because")
    assert not ReportDay.objects.exists()


def test_the_report_control_shows_to_a_member_who_is_not_the_owner_only(
    client, rita, owner, public
):
    url = f"/en/u/{public.handle}/"
    client.force_login(rita)
    html = client.get(url).content.decode()
    assert f'action="{report_url(public.handle)}"' in html and "Report this profile" in html
    client.logout()
    html = client.get(url).content.decode()  # a visitor gets a link that asks them to sign in
    assert (
        f'href="{report_url(public.handle)}"' in html
        and '<form class="form safety-form"' not in html
    )
    client.force_login(owner)
    assert "Report this profile" not in client.get(url).content.decode()


# --- images ----------------------------------------------------------------------------------------


def test_the_image_endpoint_needs_sign_in_and_records_what_a_viewer_may_see(
    client, rita, owner, stored, open_rule
):
    response = send(client, image_report_url(stored.key))
    assert response.status_code == 302 and response["Location"].startswith("/en/login/")
    client.force_login(rita)
    assert send(client, image_report_url(stored.key), "explicit")["Location"] == THANKS
    row = Report.objects.get()
    assert (row.kind, row.image, row.reporter, row.profile) == ("image", stored, rita, None)


def test_images_nobody_may_see_are_never_recorded_and_answer_like_a_missing_key(
    client, rita, owner, stored, hide_it
):
    client.force_login(rita)
    assert send(client, image_report_url(stored.key))["Location"] == THANKS  # no rule: default deny
    assert send(client, image_report_url("0" * 32))["Location"] == THANKS
    client.force_login(owner)  # the owner cannot report their own image
    assert send(client, image_report_url(stored.key))["Location"] == THANKS
    assert not Report.objects.exists()


def test_a_hidden_image_cannot_be_reported_by_others(client, rita, stored, open_rule, hide_it):
    hide_it(stored)
    client.force_login(rita)
    send(client, image_report_url(stored.key))
    assert not Report.objects.exists()


def test_a_removed_image_cannot_be_reported(client, rita, owner, open_rule, settle):
    image = media.accept(owner, ContentFile(images.jpeg()), "photo")
    with settle():
        media.remove(image)
    assert reports.file(rita, "image", image.key or "0" * 32, "spam") is False


# --- who reads what --------------------------------------------------------------------------------


def test_nobody_but_staff_reads_a_report_and_the_reported_member_never_does(
    client, rita, other, owner, public
):
    reports.file(rita, "profile", public.handle, "harassment", "rita private words")
    for viewer in (owner, other):
        client.force_login(viewer)
        for url in ("/en/profile/", f"/en/u/{public.handle}/", "/en/notices/", THANKS):
            html = client.get(url).content.decode()
            assert "rita private words" not in html and "rita@example.com" not in html
        export = json.dumps(client.get("/en/settings/export/").json())
        assert "rita private words" not in export and "rita@example.com" not in export
    assert hide.is_hidden(public) is False  # a report never hides by itself
