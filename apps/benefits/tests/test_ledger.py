"""The append-only ledger (G5): lines are never changed or deleted, a whole life of an offer replays to the stored balances and the reservation rows, a balance changed outside the ledger is caught, and a deleted account leaves every unit accounted for and nothing about the person."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db.models import F

from apps.accounts import services as accounts
from apps.benefits import engine, gate, ledger
from apps.benefits.models import LedgerEntry, Offer

from .conftest import NOON

pytestmark = pytest.mark.django_db
HOLD = timedelta(hours=72)


def test_lines_are_never_changed_or_deleted(engine_on, make_offer):
    offer = make_offer()
    engine.release(offer, NOON)
    line = LedgerEntry.objects.get(offer=offer)
    line.units = 5
    with pytest.raises(TypeError):
        line.save()
    with pytest.raises(TypeError):
        line.delete()
    with pytest.raises(TypeError):
        LedgerEntry.objects.filter(offer=offer).update(units=5)
    with pytest.raises(TypeError):
        LedgerEntry.objects.filter(offer=offer).delete()
    assert LedgerEntry.objects.get(offer=offer).units == 1


def test_a_whole_life_replays_to_the_balances_and_the_rows(
    engine_on, make_offer, members, staff_user
):
    people = members(4)
    offer = make_offer(units=40, value_per_unit=Decimal("2.50"))
    engine.run(NOON)  # releases 4 and holds one for each member
    holds = list(offer.reservations.order_by("pk"))
    engine.claim(people[0], holds[0], NOON)
    engine.claim(people[1], holds[1], NOON)
    engine.redeem(staff_user, holds[0], NOON + timedelta(hours=1))
    engine.run(NOON + HOLD)  # the two unclaimed holds expire; nobody new may take them
    assert ledger.audit() == {}
    engine.run(offer.ends_at)  # the offer ends: stock and pool go back
    engine.run(offer.use_by)  # the claimed but unused unit goes back too
    offer.refresh_from_db()
    assert ledger.replay(offer) == ledger.balances(offer)
    assert ledger.balances(offer) == {
        "stock": 0,
        "pool": 0,
        "held": 0,
        "claimed": 0,
        "redeemed": 1,
        "donated": 0,
        "returned": 39,
    }
    kinds = set(offer.ledger.values_list("kind", flat=True))
    assert kinds == {"released", "reserved", "claimed", "redeemed", "expired", "returned"}
    assert ledger.audit() == {}
    for line in offer.ledger.all():
        assert line.value == line.units * Decimal("2.50") and line.currency == "USD"


def test_a_balance_changed_outside_the_ledger_is_caught(engine_on, make_offer):
    offer = make_offer()
    engine.release(offer, NOON)
    Offer.objects.filter(pk=offer.pk).update(pool=F("pool") - 1, stock=F("stock") + 1)
    report = ledger.audit()
    assert list(report) == [offer.pk] and "replays to" in report[offer.pk][0]


def test_a_row_changed_outside_the_ledger_is_caught(engine_on, make_offer, members):
    (vera,) = members(1)
    offer = make_offer()
    engine.release(offer, NOON)
    hold, _why = engine.reserve(vera, offer, NOON)
    type(hold).objects.filter(pk=hold.pk).update(state="claimed")  # no ledger line
    assert offer.pk in ledger.audit()


def test_a_deleted_account_leaves_every_unit_accounted_for(engine_on, make_offer, members):
    (vera,) = members(1)
    offer = make_offer()
    engine.release(offer, NOON)
    hold, _why = engine.claim_offer(vera, offer, NOON)
    vera.delete()
    hold.refresh_from_db()
    assert hold.member is None and hold.state == "claimed"
    assert offer.ledger.filter(actor__isnull=False).count() == 0
    assert ledger.audit() == {}


def test_download_my_data_lists_the_members_units_and_setting(engine_on, make_offer, members):
    vera, walt = members(2)
    gate.set_benefits_safe(vera, True)
    offer = make_offer(title="Free coffee")
    engine.release(offer, NOON)
    engine.claim_offer(vera, offer, NOON)
    mine = accounts.export_data(vera)["benefits"]
    assert mine["benefits_safe"] is True
    assert [(u["offer"], u["business"], u["state"], u["value"]) for u in mine["units"]] == [
        ("Free coffee", "Corner Shop", "claimed", "5.00")
    ]
    assert accounts.export_data(walt)["benefits"] == {
        "benefits_safe": False,
        "nominations": [],
        "units": [],
    }
