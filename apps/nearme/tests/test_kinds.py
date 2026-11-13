"""Near-me for volunteer days and Perks (N2): nearest first, cause filter, one country only (M1), the typed-place fallback, the useful empty state, and that no visitor position is kept."""

from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.events.models import Event
from apps.events.tests.conftest import make_day
from apps.nearme import kinds, models, places
from apps.nearme.models import OrgCause
from apps.rewards import perkdata
from apps.rewards.models import Pledge

from .conftest import make_org

pytestmark = pytest.mark.django_db
SAN_MARCOS = {
    "city": "San Marcos",
    "latitude": Decimal("29.883300"),
    "longitude": Decimal("-97.941100"),
}
DALLAS = {"city": "Dallas", "latitude": Decimal("32.776700"), "longitude": Decimal("-96.797000")}
TEL_AVIV = {
    "city": "Tel Aviv",
    "country": "IL",
    "latitude": Decimal("32.080900"),
    "longitude": Decimal("34.780500"),
}


def shop(django_user_model, name, city, country="US"):
    """A business with its own owner (one person may run only five organizations)."""
    owner = django_user_model.objects.create_user(
        f"{name[:3]}{city[:2]}@example.com".replace(" ", "")
    )
    return make_org(owner, name, city, country=country, kind="business")


def pledge(org, lat, lng, **fields):
    category = perkdata.categories()[0][0]
    return Pledge.objects.create(
        org=org, category=category, address="1 Main Street", latitude=lat, longitude=lng,
        discount_percent=5, **fields,
    )  # fmt: skip


@pytest.fixture
def days(cities):
    made = {
        "austin": make_day(cities["austin"], title="Austin pantry"),
        "marcos": make_day(cities["marcos"], title="Marcos shelter", **SAN_MARCOS),
        "dallas": make_day(cities["dallas"], title="Dallas books", **DALLAS),
        "telaviv": make_day(cities["telaviv"], title="Tel Aviv kitchen", **TEL_AVIV),
    }
    made["marcos"].causes.create(cause="food")
    return made


def titles(result):
    return [item.title for item in result.cards]


def test_days_nearest_first_inside_the_distance(days):
    here = places.locate("US", "Austin")
    found = kinds.days("US", "", here, 60)
    assert titles(found) == ["Austin pantry", "Marcos shelter"]
    assert found.cards[0].km < found.cards[1].km < 60
    assert titles(kinds.days("US", "", here, 400))[-1] == "Dallas books"


def test_days_filter_by_cause_through_the_day_or_its_nonprofit(days, cities):
    here = places.locate("US", "Austin")
    assert titles(kinds.days("US", "food", here, 400)) == ["Marcos shelter"]
    OrgCause.objects.create(org=cities["dallas"], cause="food")
    assert titles(kinds.days("US", "food", here, 400)) == ["Marcos shelter", "Dallas books"]
    assert kinds.days("US", "housing", here, 400).cards == []


def test_a_past_cancelled_or_unapproved_day_is_not_listed(days, cities, owner):
    Event.objects.filter(pk=days["austin"].pk).update(status="cancelled")
    pending = make_org(owner, "Pending Pantry", "Austin", status="pending")
    make_day(pending, title="Pending day")
    here = places.locate("US", "Austin")
    assert titles(kinds.days("US", "", here, 60)) == ["Marcos shelter"]


def test_each_country_sees_only_its_own_days_and_perks(days, cities, django_user_model):
    shop_us = shop(django_user_model, "Austin Bakery", "Austin")
    shop_il = shop(django_user_model, "Tel Aviv Cafe", "Tel Aviv", "IL")
    pledge(shop_us, Decimal("30.2672"), Decimal("-97.7431"))
    pledge(shop_il, Decimal("32.0809"), Decimal("34.7805"))
    assert titles(kinds.days("US", "", None)) == ["Austin pantry", "Marcos shelter", "Dallas books"]
    assert titles(kinds.days("IL", "", None)) == ["Tel Aviv kitchen"]
    assert titles(kinds.perks("US")) == ["Austin Bakery"]
    assert titles(kinds.perks("IL")) == ["Tel Aviv Cafe"]
    assert (
        kinds.days("IL", "", places.locate("IL", "Tel Aviv"), 5000).cards[0].title
        == "Tel Aviv kitchen"
    )
    assert titles(kinds.days("US", "", places.locate("US", "Austin"), 20000)) == [
        "Austin pantry", "Marcos shelter", "Dallas books",
    ]  # fmt: skip


def test_perks_nearest_first_and_an_ended_pledge_is_gone(cities, django_user_model):
    near = shop(django_user_model, "Near Shop", "Austin")
    far = shop(django_user_model, "Far Shop", "Dallas")
    gone = shop(django_user_model, "Gone Shop", "Austin")
    pledge(far, Decimal("32.7767"), Decimal("-96.7970"))
    pledge(near, Decimal("30.2700"), Decimal("-97.7400"))
    pledge(gone, Decimal("30.2672"), Decimal("-97.7431"), ended_at="2026-01-01T00:00:00Z")
    here = places.locate("US", "Austin")
    assert titles(kinds.perks("US", here, 400)) == ["Near Shop", "Far Shop"]
    assert titles(kinds.perks("US", here, 20)) == ["Near Shop"]


def test_the_typed_place_works_with_no_location_and_no_javascript(client, days, on):
    client.cookies["bv_market"] = "US"
    page = client.get(
        reverse("nearme:find"), {"tab": "opportunities", "near": "Austin", "within": "50"}
    ).content.decode()
    assert page.index("Austin pantry") < page.index("Marcos shelter")
    assert "Dallas books" not in page and "Tel Aviv kitchen" not in page
    assert "data-lat" not in page  # sorted by the server from the typed place


def test_no_visitor_position_is_read_stored_or_cached(client, days, on):
    client.cookies["bv_market"] = "US"
    tables = (Event, models.OrgPlace, models.OrgCause)
    before = [model.objects.count() for model in tables]
    response = client.get(
        reverse("nearme:find"),
        {"tab": "opportunities", "lat": "30.123456", "lng": "-97.654321", "near": "Austin"},
    )
    assert [model.objects.count() for model in tables] == before
    assert "no-store" in response["Cache-Control"] and "private" in response["Cache-Control"]
    body = response.content.decode()
    assert 'name="lat"' not in body and 'value="30.123456"' not in body  # no field takes it back
    assert not response.cookies.get("lat") and not any("lat" in c for c in response.cookies)
    assert not client.session.keys() or "lat" not in str(dict(client.session))


def test_an_empty_list_still_shows_the_nearest_nonprofits_and_the_waiting_list(client, cities, on):
    client.cookies["bv_market"] = "US"
    page = client.get(
        reverse("nearme:find"),
        {"tab": "nonprofits", "cause": "health", "near": "Austin", "within": "5"},
    ).content.decode()
    assert "data-near-empty" in page
    assert (
        page.index("Austin Pantry")
        < page.index("San Marcos Shelter")
        < page.index("Dallas Library")
    )
    assert "Tel Aviv Kitchen" not in page and "Haifa" not in page
    assert reverse("waitlist:join") in page


def test_the_nearest_nonprofits_never_cross_the_border(client, cities, on):
    client.cookies["bv_market"] = "IL"
    page = client.get(
        reverse("nearme:find"),
        {"tab": "nonprofits", "cause": "health", "near": "Haifa", "within": "5"},
    ).content.decode()
    assert "Haifa Animals" in page and "Austin Pantry" not in page


def test_the_days_query_count_is_fixed(days):
    here = places.locate("US", "Austin")
    with CaptureQueriesContext(connection) as ctx:
        kinds.days("US", "food", here, 400)
    assert len(ctx) == 1
