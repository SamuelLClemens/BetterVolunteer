"""A private site's exact address shows only to confirmed volunteers and the team (OP1): never in the page, the list, the calendar, the search, the calendar file, the structured data or the near-me lists."""

import json

import pytest
from django.urls import reverse

from apps.events import roles
from apps.events.models import SignUp

from .conftest import detail_url, make_day

SECRET = "77 Hidden Lane"


@pytest.fixture
def private_day(org):
    return make_day(org, address=SECRET, private_site=True, title="Home visits", city="Austin")


def pages(private_day):
    return [
        detail_url(private_day),
        reverse("events:ics", kwargs={"pk": private_day.pk}),
        reverse("events:list"),
        reverse("events:calendar") + "?view=list",
    ]


def test_a_visitor_never_sees_the_address_or_the_pin(client, private_day):
    for url in pages(private_day):
        body = client.get(url).content.decode()
        assert SECRET not in body and "Hidden" not in body, url
        assert "30.2672" not in body and "-97.7431" not in body, url
    assert client.get(detail_url(private_day)).status_code == 200


def test_a_signed_in_person_who_has_not_joined_never_sees_it(client, private_day, volunteer):
    client.force_login(volunteer)
    for url in pages(private_day):
        assert SECRET not in client.get(url).content.decode(), url


def test_the_search_cannot_find_a_day_by_its_address(client, private_day):
    assert "Home visits" not in client.get(reverse("events:list") + "?q=Hidden").content.decode()


def test_the_structured_data_has_no_street_and_no_pin(client, private_day):
    body = client.get(detail_url(private_day)).content.decode()
    start = body.index('<script type="application/ld+json">') + len(
        '<script type="application/ld+json">'
    )
    data = json.loads(body[start : body.index("</script>", start)])
    place = data["jobLocation"]
    assert "streetAddress" not in place["address"] and "geo" not in place


def test_a_confirmed_volunteer_sees_the_address_and_gets_it_in_the_calendar_file(
    client, private_day, volunteer
):
    SignUp.objects.create(event=private_day, user=volunteer)
    client.force_login(volunteer)
    assert SECRET in client.get(detail_url(private_day)).content.decode()
    ics = client.get(reverse("events:ics", kwargs={"pk": private_day.pk})).content.decode()
    assert SECRET in ics and "GEO:" in ics


def test_the_team_sees_it(client, private_day, owner):
    client.force_login(owner)
    assert SECRET in client.get(detail_url(private_day)).content.decode()


def test_a_person_waiting_or_asking_is_not_confirmed_yet(private_day, volunteer):
    assert not roles.site_visible(volunteer, private_day)
    assert not roles.site_visible(type("Nobody", (), {"is_authenticated": False})(), private_day)


def test_a_public_site_is_unchanged(client, org):
    day = make_day(org, address=SECRET)
    assert SECRET in client.get(detail_url(day)).content.decode()


def test_a_private_site_stays_off_the_near_me_lists(private_day):
    from apps.nearme import kinds

    found = kinds.days("US", "", None, 0)
    assert private_day.title not in [card.title for card in found.cards]
