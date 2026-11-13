"""SU1: the metro grouping (data/metros.json), the cause words and the shortlist of a metro."""

from apps.nearme import places
from apps.orgs import metros, shortlist, supply
from apps.orgs.models import RegistryClaim, RegistryStatus

from .su1_data import CHURCH, entries, page, settings_with


def test_every_listed_city_is_found_in_places_json_and_a_metro_has_one_country():
    for metro in metros.all_metros():
        assert metro.country in ("US", "IL")
        for city in metro.cities:
            assert places.locate(metro.country, city) is not None, (metro.id, city)
    ids = [m.id for m in metros.all_metros()]
    assert len(ids) == len(set(ids))
    assert {m.country for m in metros.all_metros()} == {"US", "IL"}


def test_a_text_is_placed_in_one_metro_of_its_own_country_only():
    assert metros.metro_id_of("US", "Brooklyn, NY") == "nyc"
    assert metros.metro_id_of("US", "  brooklyn ") == "nyc"  # a bare name that one metro owns
    assert metros.metro_id_of("US", "Brooklyn, NJ") == ""  # not the same place
    assert metros.metro_id_of("US", "Arlington") == ""  # Massachusetts and Virginia both: ambiguous
    assert metros.metro_id_of("US", "Arlington, MA") == "bos"
    assert metros.metro_id_of("IL", "תל אביב - יפו") == "tlv"
    assert metros.metro_id_of("IL", "Tel Aviv") == "tlv"
    assert (
        metros.metro_id_of("US", "Tel Aviv") == ""
        and metros.metro_id_of("IL", "Brooklyn, NY") == ""
    )
    assert metros.metro_of("US", "Boston, MA").name == "Boston"
    assert metros.metro_of("IL", "Boston, MA") is None
    assert {m.country for m in metros.for_country("IL")} == {"IL"}


def test_causes_are_read_from_the_words_in_english_and_hebrew():
    assert supply.causes_in("Example Food Bank Inc") == ["food"]
    assert supply.causes_in("Animal Rescue League", "serving older adults")[:2] == [
        "animals",
        "older-adults",
    ]  # the file's priority order
    assert supply.causes_in("Cafeteria Golf Club") == []  # "cat" is a whole word, not a part of one
    assert "food" in supply.causes_in("בנק המזון")  # the Hebrew "the" in front of a word
    assert supply.causes_in("עמותה") == []


def test_the_shortlist_keeps_unclaimed_nonprofits_of_the_metro_that_use_volunteers(db):
    entries(
        ("US", "100000001", "Brooklyn Food Pantry", "Brooklyn, NY"),
        ("US", "100000002", "Brooklyn Golf Society", "Brooklyn, NY"),  # no cause: left out
        (
            "US",
            "100000003",
            "Brooklyn Church of Food",
            "Brooklyn, NY",
            CHURCH,
        ),  # a church: left out
        ("US", "100000004", "Austin Food Bank", "Austin, TX"),  # another metro
        ("US", "100000005", "Queens Animal Rescue", "Queens, NY"),
        ("US", "100000006", "Claimed Food Pantry", "Brooklyn, NY"),
        ("US", "100000007", "Closed Food Pantry", "Brooklyn, NY", 1, RegistryStatus.INACTIVE),
        ("IL", "100000008", "Brooklyn Food Pantry", "Brooklyn, NY"),  # the other country's register
    )
    RegistryClaim.objects.create(org=_org(), country="US", identifier="100000006", state="matched")
    found = shortlist.shortlist(metros.get("nyc"))
    assert [c.identifier for c in found] == ["100000001", "100000005"]
    assert {c.metro for c in found} == {"nyc"} and {c.cause for c in found} == {"food", "animals"}
    assert shortlist.shortlist(metros.get("nyc")) == found  # two runs agree


def _org():
    from apps.orgs.models import Organization  # noqa: PLC0415

    return Organization.objects.create(
        kind="nonprofit", name="Claimed", slug="claimed", country="US"
    )


def test_a_page_and_a_public_address_raise_the_score_and_the_order_is_stable(db):
    entries(
        ("US", "100000001", "Brooklyn Food Pantry", "Brooklyn, NY"),
        ("US", "100000002", "Brooklyn Meals Kitchen", "Brooklyn, NY"),
        ("US", "100000003", "Brooklyn Hunger Fund", "Brooklyn, NY"),
    )
    plain = {c.identifier: c.score for c in shortlist.shortlist(metros.get("nyc"))}
    assert len(set(plain.values())) == 1  # equal scores: the name decides
    assert [c.name for c in shortlist.shortlist(metros.get("nyc"))] == [
        "Brooklyn Food Pantry", "Brooklyn Hunger Fund", "Brooklyn Meals Kitchen",
    ]  # fmt: skip
    page("US", "100000003", "We feed hungry families.", "hello@example.com", revenue=500000)
    top = shortlist.shortlist(metros.get("nyc"))[0]
    assert top.identifier == "100000003" and top.has_page and top.has_address
    assert top.score == plain["100000003"] + 4 + 4 + 2
    page("US", "100000001", "Hidden", "x@example.com", hidden=True)
    assert not [
        c
        for c in shortlist.shortlist(metros.get("nyc"))
        if c.identifier == "100000001" and c.has_page
    ]


def test_the_shortlist_holds_at_most_the_size_in_the_file(db, monkeypatch):
    entries(
        *[("US", f"2000000{n:02d}", f"Brooklyn Food Pantry {n}", "Brooklyn, NY") for n in range(12)]
    )
    settings_with(monkeypatch, shortlist_size=5)
    assert len(shortlist.shortlist(metros.get("nyc"))) == 5
    assert len(shortlist.shortlist(metros.get("nyc"), 8)) == 8
    assert supply.settings().shortlist_size == 5


def test_an_israeli_metro_reads_hebrew_register_names(db):
    entries(("IL", "580000001", "עמותה לסיוע לקשישים", "תל אביב - יפו", 2))
    (found,) = shortlist.shortlist(metros.get("tlv"))
    assert found.cause == "older-adults" and found.country == "IL"
    assert shortlist.shortlist(metros.get("jer")) == []
