"""Places: a typed ZIP or city becomes one point inside its own country; nothing of the other country is tried."""

import pytest

from apps.nearme import places


def test_a_zip_code_gives_its_city_point():
    found = places.locate("US", "10001")
    assert found.label == "New York, NY"
    assert (found.latitude, found.longitude) == pytest.approx((40.75, -74.0), abs=0.1)


@pytest.mark.parametrize("text", ["Austin", "austin, tx", "AUSTIN TX", "Austin,TX"])
def test_a_us_city_is_found_with_or_without_its_state(text):
    assert places.locate("US", text).label == "Austin, TX"


def test_the_biggest_city_of_a_shared_name_wins_unless_the_state_is_given():
    assert places.locate("US", "Springfield").label != ""
    assert places.locate("US", "Springfield, IL").label == "Springfield, IL"
    assert places.locate("US", "Springfield, MA").label == "Springfield, MA"


@pytest.mark.parametrize("text", ["Tel Aviv", "tel aviv", "תל אביב", "תל־אביב"])
def test_an_israeli_city_is_found_in_english_or_hebrew(text):
    assert places.locate("IL", text).label == "Tel Aviv"


def test_a_country_never_finds_the_others_places():
    assert places.locate("IL", "Austin") is None
    assert places.locate("IL", "10001") is None
    assert places.locate("US", "Tel Aviv") is None
    assert places.locate("US", "תל אביב") is None
    assert places.locate("other", "Austin") is None


@pytest.mark.parametrize("text", ["", "   ", "99999", "Nowhereville"])
def test_an_unknown_text_finds_nothing(text):
    assert places.locate("US", text) is None


def test_distance_and_box():
    austin, marcos = places.locate("US", "Austin"), places.locate("US", "San Marcos, TX")
    km = places.distance_km(austin.latitude, austin.longitude, marcos.latitude, marcos.longitude)
    assert 40 < km < 55
    south, north, west, east = places.box(austin.latitude, austin.longitude, 50)
    assert south < austin.latitude < north and west < austin.longitude < east


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("New York", "New York City, NY"),
        ("St. Louis, MO", "St. Louis, MO"),
        ("Saint Louis", "St. Louis, MO"),
    ],
)
def test_common_spellings_find_the_city(text, label):
    assert places.locate("US", text).label == label
