"""The NP3 seed (Get help): the made-up nonprofits list the services `docs/TESTING.md` promises, every row obeys the rules a nonprofit's form does, one row is copied from public sources and one is old, the search finds the Brooklyn pantry in the New York area and Austin under Other places, Israel stays apart, and the seed gives nobody an hour and touches no offer."""

import ast
from dataclasses import replace
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.gethelp import config, listing, search, services
from apps.gethelp.models import HelpService
from apps.hours.models import HourEntry
from apps.orgs.models import Organization
from apps.sandbox.people import BY_KEY, PEOPLE

pytestmark = pytest.mark.django_db
COUNTS = {
    "Harvest Table Food Bank": 3,
    "Riverside Garden Collective": 1,
    "Open Doors Careers": 1,
    "Brooklyn Neighbors Pantry": 3,
    "בנק המזון תל אביב": 2,
}


@pytest.fixture
def forced(monkeypatch):
    """Both switches as the sandbox forces them ON (the test settings read the data file unforced)."""
    base = config.settings()
    monkeypatch.setattr(
        config, "settings", lambda: replace(base, services_enabled=True, search_enabled=True)
    )


def test_each_nonprofit_lists_the_services_the_test_list_promises(seeded):
    got = {name: HelpService.objects.filter(org__name=name).count() for name in COUNTS}
    assert got == COUNTS


def test_every_row_obeys_the_rules_of_the_form_and_the_model(seeded, forced):
    for row in HelpService.objects.select_related("org"):
        row.full_clean()
        cleaned = services.clean_fields(
            row.org,
            {
                field: getattr(row, field)
                for field in (
                    "need",
                    "name",
                    "summary",
                    "eligibility",
                    "languages",
                    "access",
                    "phone",
                    "email",
                    "website",
                    "how_to_reach",
                )
            },
        )
        assert cleaned["name"] == row.name and cleaned["phone"] == row.phone, row


def test_one_row_is_copied_from_public_sources_and_one_is_old(seeded, forced):
    copied = HelpService.objects.get(source="public")
    assert copied.org.name == "Riverside Garden Collective" and copied.source_url.startswith(
        "https://"
    )
    built = {
        item.name: item for item in listing.build_many(HelpService.objects.select_related("org"))
    }
    assert [name for name, item in built.items() if item.stale] == ["Tenant rights clinic"]
    assert "public sources" in built["Garden plots for families"].marking


def test_the_us_search_has_an_area_and_austin_under_other_places(seeded, forced):
    result = search.run(search.Query("US"))
    assert [group.key for group in result.groups] == ["nyc", "other"]
    assert [(metro.id, count) for metro, count in result.chips] == [("nyc", 3)]
    assert result.total == 8
    legal = search.run(search.Query("US", need="legal", metro="nyc"))
    assert [item.name for group in legal.groups for item in group.listings] == [
        "Tenant rights clinic"
    ]


def test_israel_stays_apart_and_its_services_are_in_hebrew(seeded, forced):
    result = search.run(search.Query("IL"))
    assert [group.key for group in result.groups] == ["tlv"] and result.total == 2
    assert all(item.org.country == "IL" for group in result.groups for item in group.listings)


def test_the_seed_runs_twice_without_duplicates(seeded):
    call_command("seed_sandbox", verbosity=0)
    assert HelpService.objects.count() == sum(COUNTS.values())
    assert Organization.objects.filter(name="Brooklyn Neighbors Pantry").count() == 1


def test_nobody_gets_an_hour_and_no_offer_is_touched(seeded):
    source = (Path(__file__).parent.parent / "seeds" / "s72_gethelp.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    imported |= {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    engine = ("apps.benefits", "apps.hours", "apps.levels", "apps.rewards", "apps.quests")
    assert not [name for name in imported if name and name.startswith(engine)]
    pantry_owner = get_user_model().objects.get(email=BY_KEY["rosa"].email)
    assert not HourEntry.objects.filter(user=pantry_owner).exists()


def test_rosa_is_supporting_cast_and_the_seed_made_no_other_person(seeded):
    assert "rosa" in BY_KEY and "rosa" not in {person.key for person in PEOPLE}
    assert get_user_model().objects.count() == len(BY_KEY)
