"""E3a acceptance, hide: a hidden image leaves the public path on the next request even when a rule allows it; a hidden profile is a 404 to everyone but its owner, who reads the reason; unhide restores; every change leaves an audit line; the owner is told through E4 without the reporter or a staff note."""

import pytest
from django.urls import reverse

from apps.media import services as media
from apps.notify.models import Notice
from apps.profiles import services as profiles
from apps.safety import hide
from apps.safety.models import HideLine

pytestmark = pytest.mark.django_db


def image_url(image):
    return reverse("media:image", kwargs={"key": image.key})


def test_a_hidden_image_leaves_the_public_path_on_the_next_request_even_if_a_rule_allows_it(
    client, other, stored, open_rule, hide_it
):
    client.force_login(other)
    assert client.get(image_url(stored)).status_code == 200  # the rule says yes
    hide_it(stored)
    assert client.get(image_url(stored)).status_code == 404  # the very next request
    assert media.find(stored.key, other) is None


def test_a_hidden_image_is_still_the_owners_and_is_never_served_to_anyone_else(
    client, owner, other, staff, stored, open_rule, hide_it
):
    hide_it(stored)
    client.force_login(owner)
    assert client.get(image_url(stored)).status_code == 200
    for viewer in (other, staff):
        client.force_login(viewer)
        assert client.get(image_url(stored)).status_code == 404
    client.logout()
    assert client.get(image_url(stored)).status_code == 404


def test_showing_an_image_again_restores_the_rule(client, other, staff, stored, open_rule, hide_it):
    hide_it(stored)
    hide.set_hidden(stored, False, "mistake", staff)
    client.force_login(other)
    assert client.get(image_url(stored)).status_code == 200


def test_a_hidden_profile_is_a_404_for_another_member_a_visitor_and_staff(
    client, public, other, staff, hide_it
):
    url = f"/en/u/{public.handle}/"
    client.force_login(other)
    assert client.get(url).status_code == 200
    hide_it(public)
    for viewer in (other, staff):
        client.force_login(viewer)
        assert client.get(url).status_code == 404
    client.logout()
    assert client.get(url).status_code == 404


def test_the_owner_of_a_hidden_profile_reads_that_and_why(client, owner, public, hide_it):
    hide_it(public, "spam", note="staff only words")
    client.force_login(owner)
    for url in ("/en/profile/", f"/en/u/{public.handle}/"):
        html = client.get(url).content.decode()
        assert "Your profile is hidden from others" in html
        assert "Reason: Spam or advertising." in html
        assert "not built yet" not in html and "make your profile private" in html
        assert "staff only words" not in html and "Nothing was deleted" in html


def test_a_profile_that_is_not_hidden_shows_no_notice(client, owner, public):
    client.force_login(owner)
    assert "is hidden from others" not in client.get("/en/profile/").content.decode()


def test_the_owner_is_told_of_a_hidden_image_with_its_reason(client, owner, stored, hide_it):
    hide_it(stored, "explicit")
    client.force_login(owner)
    html = client.get("/en/profile/").content.decode()
    assert "Your photo is hidden from others" in html and "Sexual or graphic content" in html


def test_showing_a_profile_again_restores_access_and_removes_the_notice(
    client, owner, other, public, staff, hide_it
):
    hide_it(public)
    hide.set_hidden(public, False, "reviewed", staff)
    client.force_login(other)
    assert client.get(f"/en/u/{public.handle}/").status_code == 200
    client.force_login(owner)
    assert "is hidden from others" not in client.get("/en/profile/").content.decode()


def test_every_change_leaves_a_line_with_who_when_from_to_and_why(public, staff, hide_it):
    hide_it(public, "spam", note="first")
    hide.set_hidden(public, False, "mistake", staff, note="second")
    hide_it(public, "harassment")
    lines = list(HideLine.objects.filter(profile=public).order_by("id"))
    assert [(x.from_hidden, x.to_hidden, x.reason) for x in lines] == [
        (False, True, "spam"),
        (True, False, "mistake"),
        (False, True, "harassment"),
    ]
    assert all(x.by_id == staff.pk and x.at for x in lines) and lines[0].note == "first"
    assert hide.is_hidden(public)


def test_a_reason_outside_the_lists_is_refused_and_nothing_is_added(public, staff):
    for hidden, reason in ((True, "mistake"), (False, "spam"), (True, "")):
        with pytest.raises(hide.HideError):
            hide.set_hidden(public, hidden, reason, staff)
    assert not HideLine.objects.exists()


def test_a_long_note_is_cut_to_the_limit(public, staff):
    line = hide.set_hidden(public, True, "spam", staff, note="x" * 1000)
    assert len(line.note) == 300


def test_the_owner_is_told_in_the_app_with_the_reason_and_nothing_else(
    client, owner, public, staff, rita, hide_it
):
    from apps.safety import reports

    client.force_login(rita)
    reports.file(rita, "profile", public.handle, "spam", "rita says things")
    hide_it(public, "spam", note="staff only words")
    notice = Notice.objects.get(user=owner)
    assert notice.kind == "item_hidden" and notice.email == "none"
    assert notice.facts == {"what": "profile", "reason": "spam"}
    client.force_login(owner)
    html = client.get("/en/notices/").content.decode()
    assert "Your profile was hidden from others" in html and "Spam or advertising" in html
    for secret in ("rita", "staff only words", "sam@example.com"):
        assert secret not in html


def test_showing_it_again_tells_the_owner_once_and_a_repeat_hide_tells_nobody_twice(
    owner, public, staff, hide_it
):
    hide_it(public)
    hide_it(public, "spam")  # still hidden: a new line, no second notice
    hide.set_hidden(public, False, "mistake", staff)
    kinds = list(Notice.objects.filter(user=owner).order_by("id").values_list("kind", flat=True))
    assert kinds == ["item_hidden", "item_shown"]


def test_other_members_never_see_that_a_profile_was_hidden(client, public, other, hide_it):
    hide_it(public)
    client.force_login(other)
    assert profiles.can_view(other, public) is False
    assert client.get("/en/notices/").content.decode().count("hidden from others") == 0
