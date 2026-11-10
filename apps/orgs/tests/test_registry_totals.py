"""Register total tests (L7): the counts equal the tables, a market's first, cleared by a load and by `invalidate`, and the landing and nonprofit pages show them without ever failing because of them."""

import zipfile

import pytest
from django.core.management import call_command
from django.urls import reverse

from apps.orgs.models import RegistryEntry, RegistryKind, RegistryStatus
from apps.orgs.registry import browse as register

from .conftest import _entry

ACTIVE, INACTIVE, CHARITY = (
    RegistryStatus.ACTIVE,
    RegistryStatus.INACTIVE,
    RegistryKind.PUBLIC_CHARITY,
)


@pytest.fixture
def counted(db):
    """Three active US entries and one not active, two active Israeli ones (made-up)."""
    RegistryEntry.objects.bulk_create(
        [
            _entry("US", "990000001", "Example One", "Austin, TX", ACTIVE, CHARITY),
            _entry("US", "990000002", "Example Two", "Austin, TX", ACTIVE, CHARITY),
            _entry("US", "990000003", "Example Three", "Dallas, TX", ACTIVE, CHARITY),
            _entry("US", "990000004", "Example Four", "Dallas, TX", INACTIVE, CHARITY),
            _entry("IL", "589990019", "עמותה אחת", "חיפה", ACTIVE, RegistryKind.ASSOCIATION),
            _entry("IL", "589990027", "עמותה שנייה", "חיפה", ACTIVE, RegistryKind.ASSOCIATION),
        ]
    )


def test_the_totals_equal_the_tables(counted):
    assert register.totals() == {"US": 3, "IL": 2}
    for country, number in register.totals().items():
        stored = RegistryEntry.objects.filter(country=country, status=ACTIVE).count()
        assert number == stored == register.regions(country)["total"]
        assert sum(place.count for place in register.regions(country)["places"]) == number


def test_the_summary_names_the_countries_and_puts_the_market_first(counted):
    summary = register.summary(first="IL")
    assert summary["total"] == 5
    assert [(p.key, p.label, p.count) for p in summary["countries"]] == [
        ("IL", "Israel", 2),
        ("US", "United States", 3),
    ]
    assert register.summary(first="US")["countries"][0].key == "US"


def test_a_country_switched_off_is_not_counted(counted, settings):
    settings.REGISTRY_COUNTRIES = ["US"]
    assert register.totals() == {"US": 3}


def test_nothing_loaded_gives_no_summary(db):
    assert register.summary() is None


def test_a_total_that_cannot_be_read_gives_no_summary_and_no_error(monkeypatch):
    def broken():
        raise RuntimeError("the database is away")

    monkeypatch.setattr(register, "totals", broken)
    assert register.summary() is None


def test_the_landing_and_nonprofit_pages_show_the_total(client, db):
    RegistryEntry.objects.bulk_create(
        [
            _entry("US", f"99{n:07d}", f"Example Group {n}", "Austin, TX", ACTIVE, CHARITY)
            for n in range(1, 1235)
        ]
    )
    for name in ("pages:home", "pages:nonprofits"):
        html = client.get(reverse(name)).content.decode()
        assert "Listed from the official registers" in html and "1,234" in html
        assert reverse("orgs:browse_start") in html


def test_the_pages_say_nothing_while_no_register_is_loaded(client, db):
    for name in ("pages:home", "pages:nonprofits"):
        response = client.get(reverse(name))
        assert response.status_code == 200
        assert "Listed from the official registers" not in response.content.decode()


def test_the_pages_put_the_visitors_market_first(client, counted):
    client.cookies["bv_market"] = "IL"
    response = client.get(reverse("pages:nonprofits"))
    assert [p.key for p in response.context["registers"]["countries"]] == ["IL", "US"]


def test_a_failing_count_never_takes_a_page_down(client, db, monkeypatch):
    def broken():
        raise RuntimeError("the database is away")

    monkeypatch.setattr(register, "totals", broken)
    for name in ("pages:home", "pages:nonprofits"):
        assert client.get(reverse(name)).status_code == 200


def test_a_load_clears_the_counts(counted, tmp_path):
    assert register.totals()["US"] == 3  # counted and kept
    path = tmp_path / "pub78.zip"
    with zipfile.ZipFile(path, "w") as bundle:
        bundle.writestr(
            "pub78.txt",
            "990000001|Example One|Austin|TX|United States|PC\n"
            "990000002|Example Two|Austin|TX|United States|PC\n"
            "990000003|Example Three|Dallas|TX|United States|PC\n"
            "990000009|Example Nine|Dallas|TX|United States|PC\n",
        )
    call_command("load_registry", "US", source="pub78", file=str(path))
    assert register.totals()["US"] == 4
    assert register.regions("US")["total"] == 4
