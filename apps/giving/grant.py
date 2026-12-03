"""A free item or service for every member at a level (BZ5): an approved item or service pledge becomes one open `benefits.Offer` (the whole stock claimable at once, first come first served, one per member, a size picked from the business's own list). The pledge is read here and only here: the engine, gate and wall never read it (rule 8). No amount, rate or hour is stored or read."""

from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from apps.benefits import engine, gate
from apps.benefits.models import TAKEN, Offer, Reservation
from apps.measures import rules
from apps.rewards.scan import CURRENCY

from . import config, draw

KINDS = ("item", "service")
GIFT = "gift_card"  # BZ6: paced, the cards counted from a total and a face value
COUNTED = ("held", "claimed", "redeemed")  # units of a size that are gone from its stock
LOCKED = (
    "kind", "units", "audience", "level", "metro", "starts_on", "ends_on",
    "face_value_minor", "total_minor", "draw",
)  # fmt: skip


def _day_start(day):
    return timezone.make_aware(datetime.combine(day, time.min))


def refuse_rule_change(pledge, fields, options):
    """Once an offer exists, the rules members claimed under stay as they are: the number, the level, the place, the dates and the sizes. Withdraw and make a new pledge for those."""
    if not pledge.offer_id and not hasattr(pledge, "prize_draw"):
        return
    moved = [name for name in LOCKED if name in fields and fields[name] != getattr(pledge, name)]
    now = sorted((o.label, o.units) for o in pledge.options.all())
    if options is not None and sorted(options) != now:
        moved.append("options")
    if moved:
        raise ValidationError(
            "Members may already have claimed this. To change the number, the level, the place, "
            "the dates or the sizes, withdraw it and make a new pledge."
        )


def make_offer(pledge, staff, now=None):
    """On approval: make the offer (state approved: staff just approved the pledge), or, for a pledge changed and approved again, put its words back and bring the offer back. Returns the offer, or None while the switch is off or for another kind."""
    if pledge.draw:  # BZ9: a draw, never an offer; the prize becomes an offer only when accepted
        if config.draw_kind_open(pledge.kind):
            draw.open_for(pledge, now)
        return None
    gift = pledge.kind == GIFT
    if not (config.gift_enabled() if gift else config.grants_enabled() and pledge.kind in KINDS):
        return None
    now = now or timezone.now()
    if pledge.offer_id:
        offer = pledge.offer
        offer.title, offer.terms, offer.state, offer.state_note = (
            pledge.title,
            pledge.terms,
            "approved",
            "",
        )
        offer.save(update_fields=["title", "terms", "state", "state_note"])
        return offer
    limits = config.settings()
    starts = max(now, _day_start(pledge.starts_on)) if pledge.starts_on else now
    ends = (
        _day_start(pledge.ends_on + timedelta(days=1))
        if pledge.ends_on
        else starts + timedelta(days=limits.grant_days)
    )
    if ends <= starts:
        raise ValidationError("The last day has passed.")
    offer = Offer.objects.create(
        business=pledge.organization, kind=pledge.kind, title=pledge.title, terms=pledge.terms,
        units=pledge.units, stock=pledge.units,
        value_per_unit=Decimal(pledge.face_value_minor) / 100 if gift else 0,
        currency=CURRENCY[pledge.organization.country], metro=pledge.metro,
        min_level=pledge.level, level_rule="exact" if pledge.audience == "level_exact" else "up",
        claim_mode="paced" if gift else "open", starts_at=starts, ends_at=ends,
        use_by=ends + timedelta(days=limits.grant_use_by_days), per_member_limit=1,
        state="approved", created_by=pledge.submitted_by, decided_by=staff, decided_at=now,
    )  # fmt: skip
    pledge.offer = offer
    pledge.save(update_fields=["offer"])
    engine.release(
        offer, now
    )  # an open offer is all claimable at once; a paced one starts its daily share; a no-op while the engine is off
    return offer


def pause(pledge):
    """A changed pledge waits for staff again, so its offer leaves the wall until they approve the new words."""
    if pledge.offer_id and pledge.offer.state == "approved":
        Offer.objects.filter(pk=pledge.offer_id).update(state="pending")


def stop(pledge):
    """A withdrawn or rejected pledge ends its offer: units nobody claimed go back to the business (the daily job); claimed vouchers stay good."""
    if pledge.offer_id:
        Offer.objects.filter(pk=pledge.offer_id).update(state="withdrawn")
    draw.cancel(pledge)


def sizes_left(offer):
    """[(label, units left)] for the offer's sizes; empty when it has none. Units held, claimed or used are gone."""
    pledge = getattr(offer, "pledge", None)
    if pledge is None:
        return []
    used = dict(
        Reservation.objects.filter(offer=offer, state__in=COUNTED)
        .order_by()
        .values_list("option_label")
        .annotate(n=Count("pk"))
    )
    return [(o.label, o.units - used.get(o.label, 0)) for o in pledge.options.all()]


def claim(user, offer, label="", now=None):
    """The member claims one item and picks a size: (reservation, "") or (None, a reason). The member lock comes first and the offer's row after it, like the engine's own claim, and the size is counted under that lock, so the last unit of a size is never given twice."""
    now = now or timezone.now()
    if not config.grants_enabled() or offer.claim_mode != "open":
        return None, "off"
    if offer.stock:
        engine.release(offer, now)  # the daily job has not run since approval
    with transaction.atomic():
        engine._lock_member(user)
        offer = engine._locked(offer.pk)
        left = dict(sizes_left(offer))
        if left and label not in left:
            return None, "pick_size"
        if left and left[label] < 1:
            return None, "size_gone"
        hold, why = engine.claim_offer(user, offer, now)
        if hold is None:
            return None, why
        hold.option_label = label if left else ""
        hold.save(update_fields=["option_label"])
        return hold, ""


def listed(market, now=None):
    """Live open offers of one market that came from a pledge, soonest ending first. Shown while the engine is on."""
    now = now or timezone.now()
    return list(
        gate.live_offers(market, now)
        .filter(claim_mode="open", pledge__isnull=False)
        .order_by("ends_at", "pk")
    )


def status(user, offer, st, cnt, mine, now):
    """What the member sees on one offer: ("mine", reservation), ("full", ""), ("claim", sizes) or ("no", the reason). A unit they already claimed keeps showing, even after their level moved past an exact one."""
    if mine:
        return "mine", mine
    if offer.stock + offer.pool < 1:
        return "full", ""
    why = gate.refusal(st, offer, now, cnt, 0)
    if why:
        return "no", why
    left = sizes_left(offer)
    if left and not any(n for _label, n in left):
        return "full", ""
    return "claim", [(label, n) for label, n in left if n > 0]


def claimed_cell(pledge):
    """The number claimed, as the business team may read it: nothing under 10 (rules.FLOOR); a claimant's name is shown only at redemption."""
    if not pledge.offer_id:
        return None
    n = pledge.offer.reservations.filter(state__in=TAKEN).count()
    return rules.count(n)
