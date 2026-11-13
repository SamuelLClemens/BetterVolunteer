"""Near-me search: cause, distance, the cap, one country only (M1), approved nonprofits only, and a fixed number of queries."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.events.tests.conftest import make_day
from apps.nearme import places, search
from apps.nearme.models import OrgCause, OrgPlace
from apps.nearme.services import sync

from .conftest import make_org

pytestmark = pytest.mark.django_db


def names(result):
    return [card.org.name for card in result.cards]


def test_nearest_first_and_inside_the_distance(cities):
    here = places.locate("US", "Austin")
    near = search.near("US", "", here, 60)
    assert names(near) == ["Austin Pantry", "San Marcos Shelter"]
    assert near.cards[0].km < near.cards[1].km < 60
    assert names(search.near("US", "", here, 10)) == ["Austin Pantry"]
    assert "Dallas Library Friends" in names(search.near("US", "", here, 400))


def test_a_nonprofit_matches_a_cause_it_chose_or_one_its_upcoming_day_serves(cities):
    OrgCause.objects.create(org=cities["austin"], cause="food")
    day = make_day(cities["marcos"])
    day.causes.create(cause="food")
    here = places.locate("US", "Austin")
    assert names(search.near("US", "food", here, 400)) == ["Austin Pantry", "San Marcos Shelter"]
    assert search.near("US", "housing", here, 400).cards == []


def test_a_cancelled_or_past_day_does_not_count_for_a_cause(cities):
    from django.utils import timezone

    past = make_day(
        cities["dallas"],
        starts_at=timezone.now() - timezone.timedelta(days=5),
    )
    past.causes.create(cause="food")
    cancelled = make_day(cities["marcos"], status="cancelled")
    cancelled.causes.create(cause="food")
    assert search.near("US", "food", places.locate("US", "Austin"), 400).cards == []


def test_one_country_only(cities):
    assert names(search.anywhere("US", "")) == [
        "Austin Pantry",
        "Dallas Library Friends",
        "San Marcos Shelter",
    ]
    assert names(search.anywhere("IL", "")) == ["Haifa Animals", "Tel Aviv Kitchen"]
    tel_aviv = places.locate("IL", "Tel Aviv")
    assert names(search.near("IL", "", tel_aviv, 500)) == ["Tel Aviv Kitchen", "Haifa Animals"]
    assert "Tel Aviv Kitchen" not in names(
        search.near("US", "", tel_aviv, 20000)
    )  # a huge circle never crosses


def test_only_approved_nonprofits_are_listed(cities, django_user_model):
    user = django_user_model.objects.create_user("pia@example.com", display_name="Pia")
    make_org(user, "Waiting Shelter", "Austin", status="pending")
    make_org(user, "Refused Pantry", "Austin", status="rejected")
    make_org(user, "Austin Cafe", "Austin", kind="business")
    assert "Waiting Shelter" not in names(search.anywhere("US", ""))
    assert "Refused Pantry" not in names(search.anywhere("US", ""))
    assert "Austin Cafe" not in names(search.anywhere("US", ""))
    assert OrgPlace.objects.filter(org__name="Austin Cafe").count() == 0


def test_an_unlocated_city_is_listed_but_never_measured(cities, django_user_model):
    user = django_user_model.objects.create_user("quin@example.com", display_name="Quin")
    make_org(user, "Lost Pantry", "Nowhereville")
    assert "Lost Pantry" in names(search.anywhere("US", ""))
    assert "Lost Pantry" not in names(search.near("US", "", places.locate("US", "Austin"), 5000))


def test_the_next_day_and_causes_are_on_the_card(cities):
    OrgCause.objects.create(org=cities["austin"], cause="food")
    soon = make_day(cities["austin"], title="Sooner")
    make_day(
        cities["austin"],
        title="Later",
        starts_at=soon.starts_at + (soon.ends_at - soon.starts_at) * 40,
    )
    card = search.near("US", "", places.locate("US", "Austin"), 5).cards[0]
    assert card.day.title == "Sooner"
    assert card.causes == ["Food and hunger"]


def test_results_are_capped(cities, owner, monkeypatch):
    from apps.nearme import config

    monkeypatch.setattr(config, "settings", lambda: config.Settings(enabled=True, max_results=2))
    found = search.near("US", "", places.locate("US", "Austin"), 400)
    assert len(found.cards) == 2 and found.total == 3 and found.capped


def test_a_fixed_number_of_queries(cities):
    for key in ("austin", "marcos", "dallas"):
        make_day(cities[key])
    with CaptureQueriesContext(connection) as ctx:
        search.near("US", "food", places.locate("US", "Austin"), 400)
    assert len(ctx) <= 8


def test_saving_moves_the_point_and_a_business_has_none(cities):
    org = cities["austin"]
    org.city = "Dallas"
    org.save()
    assert OrgPlace.objects.get(org=org).latitude == pytest.approx(32.78, abs=0.1)
    org.country, org.city = "IL", "Tel Aviv"
    org.save()
    assert OrgPlace.objects.get(org=org).country == "IL"
    org.kind = "business"
    org.save()
    sync(org)
    assert not OrgPlace.objects.filter(org=org).exists()


def test_the_page_is_off_while_the_switch_is_off(client, cities, monkeypatch):
    from apps.nearme import config

    monkeypatch.setattr(config, "settings", lambda: config.Settings(enabled=False))
    assert client.get(reverse("nearme:search")).status_code == 404


def test_the_page_follows_the_market_and_ignores_positions_in_the_address(client, cities, on):
    client.cookies["bv_market"] = "US"
    page = client.get(
        reverse("nearme:find"),
        {"tab": "nonprofits", "near": "Austin", "lat": "30.26", "lng": "-97.74"},
    )
    body = page.content.decode()
    assert page.status_code == 200 and "Austin Pantry" in body and "Tel Aviv Kitchen" not in body
    assert 'name="lat"' not in body and 'name="lng"' not in body  # no field carries a position
    assert "no-store" in page["Cache-Control"]
    client.cookies["bv_market"] = "IL"
    body = client.get(
        reverse("nearme:find"), {"tab": "nonprofits", "near": "Austin"}
    ).content.decode()
    assert "We could not find that city" in body and "Austin Pantry" not in body
    body = client.get(
        reverse("nearme:find"), {"tab": "nonprofits", "near": "תל אביב"}
    ).content.decode()
    assert "Tel Aviv Kitchen" in body and "Austin Pantry" not in body


def test_a_bad_cause_or_distance_is_ignored(client, cities, on):
    client.cookies["bv_market"] = "US"
    page = client.get(
        reverse("nearme:find"),
        {"tab": "nonprofits", "cause": "<script>", "within": "99999", "near": ""},
    )
    assert page.status_code == 200 and "Austin Pantry" in page.content.decode()
