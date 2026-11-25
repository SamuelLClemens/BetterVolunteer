"""The RT1 seed (ratings of volunteers and red flags): the made-up nonprofits recorded what `docs/TESTING.md` promises, the seed is safe to run twice, an ended flag is hidden before the Clock's purge deletes it, and nobody gets an hour or an offer is touched, so the Clock's benefit lines print as before."""

import ast
from dataclasses import replace
from io import StringIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.benefits import config as benefits
from apps.hours.models import HourEntry
from apps.ratings import config, records
from apps.ratings.models import VolunteerRecord
from apps.sandbox import clock
from apps.sandbox.people import BY_KEY

pytestmark = pytest.mark.django_db


@pytest.fixture
def forced(monkeypatch):
    """The switch as the sandbox forces it ON (the test settings read the data file unforced)."""
    monkeypatch.setattr(config, "volunteer_ratings_enabled", lambda: True)


def person(key):
    return get_user_model().objects.get(email=BY_KEY[key].email)


def test_the_made_up_nonprofits_recorded_what_the_test_list_promises(seeded, forced):
    shown = records.about(person("seasoned"))
    assert sorted((row.org.name, row.kind) for row in shown) == [
        ("Harvest Table Food Bank", "rating"),
        ("Riverside Garden Collective", "flag"),
    ]
    rating = next(row for row in shown if row.kind == "rating")
    assert str(rating.overall) == "4.8" and len(rating.scores) == 9
    maya = records.about(person("maya"))  # her ended flag is already hidden
    assert [(row.reason, row.appeal_state) for row in maya] == [("lateness", "open")]
    assert maya[0].reply.startswith("I was late twice")


def test_an_ended_flag_is_hidden_and_the_clocks_purge_deletes_it(seeded, forced):
    assert VolunteerRecord.objects.filter(reason="left_early").count() == 1
    assert [row.reason for row in records.about(person("maya"))] == ["lateness"]
    lines = clock.run("purge_ratings")
    assert lines[0].startswith("1 ended red flags")
    assert not VolunteerRecord.objects.filter(reason="left_early").exists()
    assert clock.run("purge_ratings")[0].startswith("0 ended red flags")


def test_the_seed_is_safe_to_run_twice(seeded):
    assert VolunteerRecord.objects.count() == 4
    hours = HourEntry.objects.count()
    call_command("seed_sandbox", verbosity=0)
    assert VolunteerRecord.objects.count() == 4 and HourEntry.objects.count() == hours


def test_nobody_gets_an_hour_and_no_offer_is_touched(db, sandbox, monkeypatch):
    source = (Path(__file__).parent.parent / "seeds" / "s74_ratings.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    engine = ("apps.benefits", "apps.hours", "apps.levels", "apps.rewards", "apps.quests")
    assert not [name for name in imported if name and name.startswith(engine)]
    base = benefits.settings()  # the real sandbox forces both switches ON before it seeds; so do we
    monkeypatch.setattr(
        benefits, "settings", lambda: replace(base, enabled=True, pool_enabled=True)
    )
    call_command("seed_sandbox", verbosity=0)
    out = StringIO()
    call_command("allocate_benefits", stdout=out)  # the Clock lines of docs/TESTING.md, step 4
    assert "Expired 0, returned 0, released 4, held 6." in out.getvalue()
    assert "Ledger replay matches every offer." in out.getvalue()
