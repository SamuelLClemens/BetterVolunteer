"""The SO1 seed (crews and bring a buddy): the made-up crew holds what `docs/TESTING.md` promises, the Clock lapses the place that ran out, the seed is safe to run twice, and nobody gets an hour or an offer."""

import ast
from dataclasses import replace
from io import StringIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.benefits import config as benefits
from apps.crews import config, holds
from apps.crews.models import Crew, CrewDay, Hold
from apps.events import services as events
from apps.events.models import Event
from apps.hours.models import HourEntry
from apps.notify.kinds import CREW_DAY_HELD, HOLD_LAPSED
from apps.notify.models import Notice
from apps.sandbox import clock
from apps.sandbox.people import BY_KEY
from apps.volunteers.kinds import SPOT_OPENED

pytestmark = pytest.mark.django_db
NEW_PEOPLE = ("cleo", "priya", "marco", "tess")


@pytest.fixture
def forced(monkeypatch):
    """Both switches as the sandbox forces them ON (the test settings read the data file unforced)."""
    monkeypatch.setattr(config, "crews_enabled", lambda: True)
    monkeypatch.setattr(config, "buddy_enabled", lambda: True)


def person(key):
    return get_user_model().objects.get(email=BY_KEY[key].email)


def day(title):
    return Event.objects.get(title=title)


def test_the_made_up_crew_holds_what_the_test_list_promises(seeded, forced):
    crew = Crew.objects.get(name="Brooklyn Pantry Pals")
    assert sorted(place.user.display_name for place in crew.members.select_related("user")) == [
        "Cleo Crew",
        "Marco Silva",
        "Priya Patel",
    ]
    saturday = day("Saturday shelf stocking")
    assert events.signed_up(person("priya"), saturday)
    assert not events.signed_up(person("cleo"), saturday)
    assert holds.own_live(person("cleo"), saturday) and holds.own_live(person("marco"), saturday)
    now = Event.objects.get(pk=saturday.pk)
    assert (now.capacity, now.taken_count, now.held_count, now.spots_left) == (6, 1, 2, 3)
    assert Notice.objects.filter(user=person("cleo"), kind=CREW_DAY_HELD).count() == 1


def test_the_clock_lapses_the_place_that_ran_out_and_moves_cleo_in(seeded, forced):
    sunday = day("Sunday soup prep")
    assert (
        holds.own_live(person("marco"), sunday) is None
    )  # already past its time, though not marked
    assert not events.signed_up(person("cleo"), sunday) and sunday.waiters.count() == 1
    lines = clock.run("lapse_holds")
    assert lines == ["1 held places lapsed"]
    assert Hold.objects.get(event=sunday, user=person("marco")).state == "lapsed"
    assert events.signed_up(person("cleo"), sunday)  # the first in line moved in
    assert Notice.objects.filter(user=person("cleo"), kind=SPOT_OPENED).count() == 1
    assert Notice.objects.filter(user=person("marco"), kind=HOLD_LAPSED).count() == 1
    assert clock.run("lapse_holds") == ["0 held places lapsed"]


def test_the_free_day_has_no_sign_up_and_no_hold(seeded, forced):
    coats = day("Coat sorting")
    assert not coats.signups.exists() and not Hold.objects.filter(event=coats).exists()
    assert not CrewDay.objects.filter(event=coats).exists() and coats.capacity == 8


def test_the_seed_is_safe_to_run_twice(seeded):
    counts = (Crew.objects.count(), CrewDay.objects.count(), Hold.objects.count())
    notices = Notice.objects.count()
    call_command("seed_sandbox", verbosity=0)
    assert (Crew.objects.count(), CrewDay.objects.count(), Hold.objects.count()) == counts
    assert Notice.objects.count() == notices


def test_the_new_people_have_no_hours(seeded):
    assert not HourEntry.objects.filter(user__email__in=[BY_KEY[key].email for key in NEW_PEOPLE])


def test_nobody_gets_an_hour_and_no_offer_is_touched(db, sandbox, monkeypatch):
    source = (Path(__file__).parent.parent / "seeds" / "s76_crews.py").read_text(encoding="utf-8")
    imported = {
        node.module for node in ast.walk(ast.parse(source)) if isinstance(node, ast.ImportFrom)
    }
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
