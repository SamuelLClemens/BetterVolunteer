"""The append-only ledger (G5): every unit that moves between two balances of an offer is one line, written in the same transaction as the balance change and under the offer's row lock; replaying the lines gives back the balances and the reservation rows (docs/VISION.md section 4)."""

from collections import Counter

from django.db import IntegrityError, transaction
from django.db.models import Count, F, Sum
from django.utils import timezone

from .models import BUCKETS, MOVES, LedgerEntry, Offer

ROW_BUCKETS = ("held", "claimed", "redeemed", "donated")  # one reservation row is one unit here


class Overdrawn(Exception):
    """A balance would have gone below zero: the database refused the move and nothing changed."""


def _pair(kind, source, target):
    """The (source, target) a line of this kind moves between: the first allowed pair that fits what was named, so a caller that names nothing gets the kind's usual move."""
    pairs = MOVES[kind]
    for pair in pairs:
        if source in (None, pair[0]) and target in (None, pair[1]):
            return pair
    raise ValueError(f"a {kind} line cannot move units out of {source} into {target}")


def move(
    offer, kind, units, source=None, reservation=None, actor=None, day=None, at=None, target=None
):
    """Move `units` of an offer from one balance to another and write the line.

    The caller holds the offer's row lock inside a transaction. `source` picks the balance for a return (stock, pool, claimed or donated) or for a unit taken from the Community Pool, and `target` picks where an expired unit goes (the pool or the Community Pool). A move that would leave a balance below zero raises Overdrawn: the database checks refuse it even when a caller forgot the lock."""
    source, target = _pair(kind, source, target)
    try:
        with transaction.atomic():
            Offer.objects.filter(pk=offer.pk).update(
                **{source: F(source) - units, target: F(target) + units}
            )
    except IntegrityError as error:
        raise Overdrawn(f"offer {offer.pk}: {source} cannot give {units}") from error
    entry = LedgerEntry.objects.create(
        offer=offer,
        reservation=reservation,
        kind=kind,
        source=source,
        target=target,
        units=units,
        value=offer.value_per_unit * units,
        currency=offer.currency,
        actor=actor,
        day=day,
        at=at or timezone.now(),
    )
    offer.refresh_from_db(fields=BUCKETS)
    return entry


def replay(offer):
    """The offer's balances worked out from its ledger lines alone, starting with every unit in stock."""
    totals = dict.fromkeys(BUCKETS, 0)
    totals["stock"] = offer.units
    for source, target, units in offer.ledger.values_list("source", "target", "units"):
        totals[source] -= units
        totals[target] += units
    return totals


def balances(offer):
    """The balances stored on the offer row (what the engine reads)."""
    return {name: getattr(offer, name) for name in BUCKETS}


def rows(offer):
    """Units counted from the reservation rows: each row in a member balance is one unit, and each returned row is one unit given back from claimed."""
    states = Counter(
        dict(offer.reservations.order_by().values_list("state").annotate(n=Count("pk")))
    )
    counted = {name: states[name] for name in ROW_BUCKETS}
    counted["returned_claimed"] = states["returned"]
    return counted


def returned_from_claimed(offer):
    return (
        offer.ledger.filter(kind="returned", source="claimed").aggregate(n=Sum("units"))["n"] or 0
    )


def disagreements(offer):
    """What does not match for one offer: an empty list when the stored balances, the ledger replay and the reservation rows all agree."""
    offer.refresh_from_db()
    found = []
    stored, replayed, counted = balances(offer), replay(offer), rows(offer)
    if stored != replayed:
        found.append(f"balances {stored} but the ledger replays to {replayed}")
    for name in ROW_BUCKETS:
        if counted[name] != stored[name]:
            found.append(
                f"{name}: {stored[name]} on the offer but {counted[name]} reservation rows"
            )
    if counted["returned_claimed"] != returned_from_claimed(offer):
        found.append("returned reservation rows do not match the returned lines from claimed")
    return found


def audit(offers=None):
    """{offer id: what does not match} for every offer that disagrees; empty when the whole ledger agrees."""
    report = {}
    for offer in offers if offers is not None else Offer.objects.order_by("pk"):
        found = disagreements(offer)
        if found:
            report[offer.pk] = found
    return report
