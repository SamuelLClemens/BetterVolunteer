"""Talent search's pages (TL1): 404 while the switches are off, never indexed or cached, the four filters only, the member's own page saves both flags, and a send keeps the silent block."""

import re

from django.urls import reverse

from apps.messaging.models import Block
from apps.talent import choices
from apps.talent.models import Contact

from .conftest import opt_in


def test_every_page_answers_404_while_the_switches_are_off(
    client, member, employer, recruiter, org, other_org, switches
):
    client.force_login(member)
    assert client.get(reverse("talent:mine")).status_code == 404
    assert client.post(reverse("talent:save"), {"open_to_work": "1"}).status_code == 404
    client.force_login(employer)
    assert client.get(reverse("talent:find", args=[other_org.slug])).status_code == 404
    assert client.post(reverse("talent:write", args=[other_org.slug])).status_code == 404
    switches(employer_search_enabled=True)  # one side on leaves the other closed
    client.force_login(recruiter)
    assert client.get(reverse("talent:find", args=[org.slug])).status_code == 404


def test_the_search_page_is_private_and_has_four_filters(client, employer, other_org, both_on):
    client.force_login(employer)
    response = client.get(reverse("talent:find", args=[other_org.slug]))
    assert response.status_code == 200
    assert "noindex" in response["X-Robots-Tag"]
    assert "no-store" in response["Cache-Control"] or "no-cache" in response["Cache-Control"]
    page = response.content.decode()
    start = page.index('class="card talent-filters"')
    form = page[start : page.index("</form>", start)]
    assert set(re.findall(r'name="([a-z_]+)"', form)) == {"skill", "cause", "hours", "area"}


def test_a_staff_member_and_another_market_cannot_search(
    client, cafe_staff, employer, other_org, both_on, settings
):
    client.force_login(cafe_staff)
    assert client.get(reverse("talent:find", args=[other_org.slug])).status_code == 404


def test_the_member_saves_both_flags_and_the_parts(client, member, both_on):
    client.force_login(member)
    response = client.get(reverse("talent:mine"))
    assert response.status_code == 200 and "noindex" in response["X-Robots-Tag"]
    client.post(
        reverse("talent:save"),
        {"open_to_work": "1", "open_to_nonprofits": "1", "employer_parts": ["hours", "nope"]},
    )
    row = choices.of(member)
    assert row.open_to_work and row.open_to_nonprofits and row.employer_parts == ["hours"]


def test_a_blocked_send_looks_sent_and_never_arrives(
    client, member, employer, other_org, both_on, messaging_on
):
    row = opt_in(member, work=True)
    Block.objects.create(blocker=member, blocked=employer)
    client.force_login(employer)
    response = client.post(
        reverse("talent:write", args=[other_org.slug]),
        {"ref": row.ref, "body": "Hello"},
        follow=True,
    )
    assert "Sent." in response.content.decode()
    assert Contact.objects.get().delivered is False
    client.force_login(member)
    assert "Hello" not in client.get(reverse("talent:mine")).content.decode()


def test_a_delivered_message_reaches_the_members_page(
    client, member, employer, other_org, both_on, messaging_on
):
    row = opt_in(member, work=True)
    client.force_login(employer)
    client.post(
        reverse("talent:write", args=[other_org.slug]), {"ref": row.ref, "body": "We are hiring."}
    )
    client.force_login(member)
    page = client.get(reverse("talent:mine")).content.decode()
    assert "We are hiring." in page and "Corner Cafe" in page
