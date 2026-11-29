"""The professional side's pages (G11): the owner's page and its forms, a member's page (404 when nothing is shared), the record link (404 for every reason it may not open, nothing else on it), and the rule that a hidden recommendation never appears."""

import re
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.audience.models import PUBLIC
from apps.professional import access, links, parts
from apps.professional.models import PartAudience, RecordLink

from .conftest import endorsement, verified_day


def text(response):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", response.content.decode()))


def stock(org, coordinator, volunteer, other):
    verified_day(org, volunteer, minutes=150, skill="driving", causes=("food",))
    endorsement(org, coordinator, volunteer, words="Warm and steady.")
    endorsement(
        org, other, volunteer, status="declined", words="Hidden words.", skills=("teamwork",)
    )


def test_the_owner_page_needs_a_login_and_is_never_indexed(client, volunteer):
    response = client.get(reverse("professional:manage"))
    assert response.status_code == 302 and "login" in response["Location"]
    client.force_login(volunteer)
    response = client.get(reverse("professional:manage"))
    assert response.status_code == 200
    assert "noindex" in response["X-Robots-Tag"]


def test_the_owner_sees_every_part_with_its_audience_starting_as_only_me(
    client, volunteer, org, coordinator, walt, all_on
):
    stock(org, coordinator, volunteer, walt)
    client.force_login(volunteer)
    page = text(client.get(reverse("professional:manage")))
    assert "2 h 30 min" in page and "Warm and steady." in page and "Only me" in page
    assert (
        "Hidden words." not in page
    )  # a hidden recommendation never appears, not even to its owner
    assert page.count("Only me") >= len(parts.available())


def test_the_owner_sets_one_parts_audience_and_cannot_set_a_held_one(client, volunteer, switches):
    client.force_login(volunteer)
    url = reverse("professional:part")
    client.post(url, {"key": parts.HOURS, "audience": PUBLIC})
    assert PartAudience.objects.get(user=volunteer, key=parts.HOURS).audience == PUBLIC
    client.post(url, {"key": parts.RECOMMENDATIONS, "audience": PUBLIC})  # switch off
    assert not PartAudience.objects.filter(user=volunteer, key=parts.RECOMMENDATIONS).exists()
    client.post(url, {"key": parts.HOURS, "audience": "chosen"})  # no list
    assert PartAudience.objects.get(user=volunteer, key=parts.HOURS).audience == PUBLIC


def test_a_visitor_cannot_set_an_audience(client, volunteer):
    response = client.post(reverse("professional:part"), {"key": parts.HOURS, "audience": PUBLIC})
    assert response.status_code == 302 and not PartAudience.objects.exists()


def test_a_member_page_is_404_until_something_is_shared_with_the_viewer(
    client, world, switches, walt
):
    from apps.profiles import services  # noqa: PLC0415

    switches(view_enabled=True)
    handle = services.profile_for(world.owner).handle
    url = reverse("professional:member", args=[handle])
    assert client.get(url).status_code == 404
    access.set_part(world.owner, parts.HOURS, PUBLIC)
    assert client.get(url).status_code == 200
    switches()  # the viewing switch off
    assert client.get(url).status_code == 404
    assert client.get(reverse("professional:member", args=["nobody"])).status_code == 404


def test_a_member_page_shows_only_the_shared_parts(
    client, volunteer, org, coordinator, walt, switches
):
    from apps.profiles import services  # noqa: PLC0415

    switches(view_enabled=True)
    stock(org, coordinator, volunteer, walt)
    access.set_part(volunteer, parts.ENDORSEMENTS, PUBLIC)
    handle = services.profile_for(volunteer).handle
    page = text(client.get(reverse("professional:member", args=[handle])))
    assert "Endorsed skills" in page and "Teamwork" in page
    assert "Verified hours by skill" not in page and "2 h 30 min" not in page


def test_a_record_link_shows_the_ticked_parts_and_nothing_else(
    client, volunteer, org, coordinator, walt, all_on
):
    stock(org, coordinator, volunteer, walt)
    _link, token = links.create(volunteer, [parts.HOURS, parts.RECOMMENDATIONS], 30)
    response = client.get(reverse("professional:shared", args=[token]))
    page = text(response)
    assert response.status_code == 200
    assert "2 h 30 min" in page and "Warm and steady." in page
    assert "Hidden words." not in page  # a hidden recommendation never appears on a link
    assert "Endorsed skills" not in page and "Badges and level" not in page
    assert (
        volunteer.display_name not in page and volunteer.email not in page
    )  # the name is the member's choice
    assert response["Referrer-Policy"] == "no-referrer" and "noindex" in response["X-Robots-Tag"]
    assert "no-store" in response["Cache-Control"] or "private" in response["Cache-Control"]
    for word in ("rating", "flag", "reliab"):
        assert word not in page.lower().replace("no ratings or flags", "")


def test_the_name_shows_on_a_link_only_when_the_member_chose_it(client, volunteer, all_on):
    _link, token = links.create(volunteer, [parts.HOURS], 30, show_name=True)
    assert volunteer.display_name in text(client.get(reverse("professional:shared", args=[token])))


def test_an_expired_revoked_or_unknown_link_shows_nothing_at_all(client, volunteer, all_on):
    link, token = links.create(volunteer, [parts.HOURS], 30)
    url = reverse("professional:shared", args=[token])
    assert client.get(url).status_code == 200
    RecordLink.objects.filter(pk=link.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
    expired = client.get(url)
    assert expired.status_code == 404
    unknown = client.get(reverse("professional:shared", args=["no-such-token"]))
    assert (
        unknown.status_code == 404 and unknown.content == expired.content
    )  # nothing tells them apart
    other, other_token = links.create(volunteer, [parts.HOURS], 30)
    links.revoke(volunteer, other.pk)
    assert client.get(reverse("professional:shared", args=[other_token])).status_code == 404


def test_the_owner_makes_a_link_sees_the_address_once_and_revokes_it(client, volunteer, all_on):
    client.force_login(volunteer)
    made = client.post(
        reverse("professional:new_link"), {"parts": [parts.HOURS], "days": "7", "note": "Interview"}
    )
    assert made.status_code == 200
    address = re.search(r'value="(http[^"]+/record/[^"/]+/)"', made.content.decode()).group(1)
    assert client.get(address.split("testserver", 1)[1]).status_code == 200
    again = client.get(reverse("professional:manage"))
    assert address not in again.content.decode() and "Interview" in again.content.decode()
    link = RecordLink.objects.get(user=volunteer)
    client.post(reverse("professional:revoke_link", args=[link.pk]))
    assert client.get(address.split("testserver", 1)[1]).status_code == 404


def test_a_refused_link_changes_nothing_and_says_why(client, volunteer, all_on):
    client.force_login(volunteer)
    response = client.post(
        reverse("professional:new_link"), {"parts": [parts.HOURS], "days": "500"}, follow=True
    )
    assert not RecordLink.objects.exists() and "Choose from 1 to 90 days" in text(response)


def test_another_member_cannot_revoke_my_link(client, volunteer, walt, all_on):
    link, token = links.create(volunteer, [parts.HOURS], 30)
    client.force_login(walt)
    client.post(reverse("professional:revoke_link", args=[link.pk]))
    assert links.resolve(token)


def test_the_link_section_is_absent_while_the_switch_is_off(client, volunteer, switches):
    client.force_login(volunteer)
    assert "Record links" not in text(client.get(reverse("professional:manage")))
    assert (
        client.post(
            reverse("professional:new_link"), {"parts": [parts.HOURS], "days": "7"}
        ).status_code
        == 302
    )
    assert not RecordLink.objects.exists()


def test_settings_privacy_leads_to_the_page(client, volunteer):
    client.force_login(volunteer)
    assert (
        reverse("professional:manage") in client.get(reverse("profiles:privacy")).content.decode()
    )


def test_the_data_export_lists_audiences_and_links_without_the_address(volunteer, all_on):
    from apps.accounts import services as accounts  # noqa: PLC0415

    access.set_part(volunteer, parts.HOURS, PUBLIC)
    _link, token = links.create(volunteer, [parts.HOURS], 30, note="Interview")
    exported = accounts._exporters["professional"](volunteer)
    assert exported["parts"][parts.HOURS]["audience"] == PUBLIC
    assert exported["record_links"][0]["note"] == "Interview"
    assert token not in str(exported)
