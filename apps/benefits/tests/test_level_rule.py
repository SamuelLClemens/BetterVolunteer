"""The level rule and claim mode on an offer (BZ4): an offer is for a level and above (the default) or for exactly one level; claim mode defaults to paced and nothing reads it yet."""

import pytest

from apps.benefits import engine, gate, wall

from .conftest import NOON

pytestmark = pytest.mark.django_db


def released(offer):
    engine.release(offer, NOON)
    offer.refresh_from_db()
    return offer


def exact(make_offer, level):
    offer = make_offer(min_level=level)
    offer.level_rule = "exact"
    offer.save(update_fields=["level_rule"])
    return released(offer)


def test_the_defaults_keep_every_existing_offer_as_it_was(make_offer):
    offer = make_offer(min_level=2)
    assert (offer.level_rule, offer.claim_mode) == ("up", "paced")


def test_an_exact_offer_is_only_for_members_at_that_level(engine_on, make_offer, members):
    (low,) = members(1, hours=8)  # level 1
    (right,) = members(1, hours=30)
    (high,) = members(1, hours=60)  # level 4
    level = gate.standing(right, NOON).level
    assert 1 < level < gate.standing(high, NOON).level
    offer = exact(make_offer, level)
    assert engine.reserve(low, offer, NOON) == (None, "level")
    assert engine.reserve(high, offer, NOON) == (None, "level")
    assert engine.reserve(right, offer, NOON)[1] == ""


def test_the_level_check_is_one_function_for_both_rules():
    from types import SimpleNamespace

    up = SimpleNamespace(min_level=3, level_rule="up")
    only = SimpleNamespace(min_level=3, level_rule="exact")
    assert [gate.level_fails(n, up) for n in (2, 3, 4)] == [True, False, False]
    assert [gate.level_fails(n, only) for n in (2, 3, 4)] == [True, False, True]


def test_the_refusal_sentence_says_which_rule(make_offer):
    offer = make_offer(min_level=3)
    assert "opens at level 3" in str(wall.sentence("level", offer))
    offer.level_rule = "exact"
    assert "for members at level 3" in str(wall.sentence("level", offer))
