"""The pages of event proposals (slice EV1): who reaches each, the report that hides a day, and that no table or page gives an hour a money value."""

import pytest
from django.apps import apps
from django.urls import reverse

from apps.events import services as events
from apps.proposals import services
from apps.proposals.models import Proposal

from .conftest import accepted, data, member_of, propose

pytestmark = pytest.mark.django_db


def form_post(host, **changes):
    values = data(**changes)
    start, end = values["starts_at"], values["ends_at"]
    return {
        "host": host.pk,
        "title": values["title"],
        "description": values["description"],
        "timezone": "America/Chicago",
        "starts_at": start.astimezone(start.tzinfo).strftime("%Y-%m-%dT%H:%M"),
        "ends_at": (end).strftime("%Y-%m-%dT%H:%M"),
        "venue_name": "Zilker Park",
        "address": "2100 Barton Springs Rd",
        "city": "Austin",
        "pin": "30.2672, -97.7431",
        "radius_m": 150,
        "public_place": "on",
        "typed_name": "Vera Test",
    }


def test_anonymous_people_are_sent_to_log_in(switch_on, client, org):
    for url in (
        reverse("proposals:propose"),
        reverse("proposals:mine"),
        reverse("proposals:queue", args=[org.slug]),
    ):
        assert client.get(url).status_code == 302


def test_the_form_posts_a_proposal(switch_on, client, adult, org):
    client.force_login(adult)
    assert client.get(reverse("proposals:propose")).status_code == 200
    response = client.post(reverse("proposals:propose"), form_post(org))
    assert response.status_code == 302, response.content.decode()[:3000]
    assert Proposal.objects.get().proposer == adult
    assert client.get(reverse("proposals:mine")).status_code == 200


def test_the_queue_is_for_the_host_team_only(
    switch_on, client, adult, org, other_org, coordinator, owner, stranger
):
    proposal = propose(adult, org)
    url = reverse("proposals:queue", args=[org.slug])
    client.force_login(stranger)
    assert client.get(url).status_code == 404  # another organisation's team page looks absent
    client.force_login(adult)
    assert client.get(url).status_code == 404
    client.force_login(owner)
    assert proposal.title in client.get(url).content.decode()
    decide = reverse("proposals:decide", args=[org.slug, proposal.pk])
    client.force_login(stranger)
    assert client.post(decide, {"action": "accept"}).status_code == 404
    client.force_login(coordinator)
    assert client.post(decide, {"action": "accept"}).status_code == 302
    assert Proposal.objects.get(pk=proposal.pk).status == "accepted"


def test_the_risk_form_signs_the_person_up(switch_on, client, adult, org, coordinator):
    day = accepted(adult, org, member_of(org, coordinator))
    client.force_login(adult)
    page = client.get(day.get_absolute_url()).content.decode()
    assert "own risk" in page and "Report this day" in page
    client.post(reverse("proposals:accept_risk", args=[day.pk]))
    assert day.signups.filter(user=adult).exists()


def test_a_report_hides_the_day_from_lists_and_strangers(
    switch_on, client, adult, volunteer_two, org, coordinator
):
    day = accepted(adult, org, member_of(org, coordinator))
    assert day in events.listed()
    client.force_login(volunteer_two)
    client.post(reverse("proposals:report", args=[day.pk]), {"note": "not public"})
    assert day not in events.listed()
    assert events.find(volunteer_two, day.pk) is None
    assert events.find(coordinator, day.pk) is not None  # the host team still sees it
    assert client.get(day.get_absolute_url()).status_code == 404
    proposal = Proposal.objects.get(event=day)
    assert proposal.hidden
    services.restore(proposal)
    assert day in events.listed()


def test_no_table_of_the_app_has_a_money_field():
    banned = ("price", "amount", "reward", "currency", "money", "pay", "wage", "cost", "value")
    for model in apps.get_app_config("proposals").get_models():
        for field in model._meta.get_fields():
            assert not any(word in field.name for word in banned), f"{model.__name__}.{field.name}"
