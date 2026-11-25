"""The search logic: which services a Query finds (the visible services of the approved nonprofits of ONE country), the areas and their counts, the language and accessibility filters, the order and the cap on what one page lists."""

from datetime import timedelta

import pytest
from django.http import QueryDict
from django.utils import timezone

from apps.gethelp import listing, search
from apps.gethelp.models import HelpService

from .conftest import make_service

pytestmark = pytest.mark.django_db


def found(result):
    """[(area key, [service names])] of a Result."""
    return [(group.key, [item.name for item in group.listings]) for group in result.groups]


@pytest.fixture
def world(nonprofit_in, all_on):
    """Two nonprofits in the New York metro, one in Austin (in no listed metro) and one in Tel Aviv, each with services."""
    brooklyn = nonprofit_in("Brooklyn Neighbors", "Brooklyn, NY")
    queens = nonprofit_in("queens table", "Queens, NY")
    austin = nonprofit_in("Austin Pantry", "Austin")
    tel_aviv = nonprofit_in("בנק מזון", "Tel Aviv", country="IL")
    make_service(brooklyn, name="Hot meals", languages=["en", "es"], access=["wheelchair"])
    make_service(brooklyn, name="Legal clinic", need="legal", languages=["es"])
    make_service(queens, name="Pantry", languages=["en"])
    make_service(austin, name="Groceries")
    make_service(tel_aviv, name="ארוחות חמות", languages=["he"])
    return {"brooklyn": brooklyn, "queens": queens, "austin": austin, "tel_aviv": tel_aviv}


def test_a_country_finds_only_its_own_nonprofits(world):
    us, il = search.run(search.Query("US")), search.run(search.Query("IL"))
    assert us.total == 4 and il.total == 1
    assert found(il) == [("tlv", ["ארוחות חמות"])]
    assert all("ארוחות" not in item.name for group in us.groups for item in group.listings)


def test_the_need_narrows_the_list(world):
    assert found(search.run(search.Query("US", need="legal"))) == [("nyc", ["Legal clinic"])]
    assert search.run(search.Query("US", need="housing")).total == 0


def test_language_and_accessibility_narrow_it_and_every_mark_must_be_there(world):
    spanish = search.run(search.Query("US", language="es"))
    assert sorted(item.name for g in spanish.groups for item in g.listings) == [
        "Hot meals",
        "Legal clinic",
    ]
    ramp = search.run(search.Query("US", access=("wheelchair",)))
    assert found(ramp) == [("nyc", ["Hot meals"])]
    assert search.run(search.Query("US", language="es", access=("wheelchair",))).total == 1
    assert search.run(search.Query("US", access=("wheelchair", "quiet"))).total == 0


def test_the_areas_come_biggest_first_with_the_unplaced_last(world):
    result = search.run(search.Query("US"))
    assert found(result) == [
        ("nyc", ["Hot meals", "Legal clinic", "Pantry"]),
        ("other", ["Groceries"]),
    ]
    assert [(metro.id, count) for metro, count in result.chips] == [("nyc", 3)]


def test_a_chosen_area_lists_that_area_alone_and_the_chips_stay(world):
    result = search.run(search.Query("US", metro="nyc"))
    assert found(result) == [("nyc", ["Hot meals", "Legal clinic", "Pantry"])]
    assert result.chosen.id == "nyc" and result.total == 3
    empty = search.run(search.Query("US", metro="phl"))  # a real area with no match
    assert empty.groups == [] and empty.total == 0 and empty.chosen.id == "phl"
    assert [metro.id for metro, _count in empty.chips] == ["nyc"]


def test_the_order_is_the_nonprofits_name_then_the_service_name_ignoring_case(world):
    names = [item.name for item in search.run(search.Query("US", metro="nyc")).groups[0].listings]
    # Brooklyn Neighbors (two services, by name), then "queens table" although it starts in lower case
    assert names == ["Hot meals", "Legal clinic", "Pantry"]


def test_hidden_services_unapproved_nonprofits_and_businesses_never_show(world, other_org):
    HelpService.objects.filter(name="Hot meals").update(hidden=True)
    world["queens"].status = "pending"
    world["queens"].save()
    make_service(other_org, name="A business row")  # a business can hold a row only by hand
    assert found(search.run(search.Query("US"))) == [
        ("nyc", ["Legal clinic"]),
        ("other", ["Groceries"]),
    ]


def test_the_cap_cuts_the_list_and_still_says_how_many_matched(world, help_switch):
    help_switch(max_results=2)
    result = search.run(search.Query("US"))
    assert result.total == 4 and result.shown == 2
    assert found(result) == [("nyc", ["Hot meals", "Legal clinic"])]


def test_the_address_of_a_request_ignores_values_the_lists_do_not_hold(world):
    get = QueryDict("need=bogus&metro=jer&language=xx&access=wheelchair&access=jetpack")
    query = search.parse(get, "US")  # "jer" is an Israeli area
    assert (query.need, query.metro, query.language, query.access) == ("", "", "", ("wheelchair",))
    il = search.parse(QueryDict("metro=jer&need=food&language=he"), "IL")
    assert (il.need, il.metro, il.language) == ("food", "jer", "he")


def test_a_link_keeps_the_choices_and_always_writes_the_need(world):
    query = search.Query("US", "food", "nyc", "es", ("wheelchair", "quiet"))
    assert search.address(query, need="") == (
        "?need=&metro=nyc&language=es&access=wheelchair&access=quiet"
    )
    assert search.address(query, metro="") == (
        "?need=food&language=es&access=wheelchair&access=quiet"
    )
    assert search.address(search.Query("US")) == "?need="


def test_a_listing_says_when_it_was_last_changed_and_when_that_is_long_ago(world):
    row = HelpService.objects.get(name="Pantry")
    now = listing.build_many([row])[0]
    assert now.stale == "" and now.updated_on == timezone.localdate()
    HelpService.objects.filter(pk=row.pk).update(updated_at=timezone.now() - timedelta(days=400))
    old = listing.build_many([HelpService.objects.get(pk=row.pk)])[0]
    assert "Check before you go" in old.stale
    assert (
        listing.build_many(
            [HelpService.objects.get(pk=row.pk)], today=timezone.localdate() - timedelta(days=380)
        )[0].stale
        == ""
    )
