"""The BZ9 seed (prize draws): Corner Bookshop has one open draw with 12 entries and one drawn draw whose published seed repeats the pick of Sam Seasoned, who has a prize to answer; no offer exists before Sam accepts."""

from dataclasses import replace

import pytest

from apps.benefits.models import Offer
from apps.giving import config, draw
from apps.giving.draw_models import Draw, DrawResult
from apps.sandbox import helpers
from apps.sandbox.seeds.s90_draws import DONE, OPEN
from apps.sandbox.tests.world import seeded_world

pytestmark = pytest.mark.django_db


@pytest.fixture(scope="module")
def _seeded_world(django_db_setup, django_db_blocker):
    """The world for this file is built with the giving switches forced on, as `forced` does for each test."""
    base = config.settings()
    on = {"pledges_enabled": True, "grants_enabled": True, "winners_enabled": True}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(config, "settings", lambda: replace(base, **on))
        with seeded_world(django_db_blocker):
            yield


@pytest.fixture
def forced(monkeypatch):
    """The giving switches as the sandbox forces them ON (the test settings read the file unforced)."""
    base = config.settings()
    on = {"pledges_enabled": True, "grants_enabled": True, "winners_enabled": True}
    monkeypatch.setattr(config, "settings", lambda: replace(base, **on))


def test_the_open_draw_shows_twelve_entries(forced, seeded):
    found = Draw.objects.get(pledge__title=OPEN)
    assert found.state == "open" and found.entries.count() == 12
    assert draw.entries_shown(found).state == "value"


def test_the_drawn_prize_is_sams_by_the_published_method(forced, seeded):
    found = Draw.objects.get(pledge__title=DONE)
    sam = helpers.user("seasoned")
    order = list(found.entries.order_by("pk").values_list("member_id", flat=True))
    assert found.state == "drawn" and found.entries_count == 12
    assert draw.pick(found.seed, found.pk, 1, found.entries_digest, order) == sam.pk
    result = DrawResult.objects.get(draw=found)
    assert result.member == sam and result.state == "offered"
    assert not Offer.objects.filter(title=DONE).exists()
