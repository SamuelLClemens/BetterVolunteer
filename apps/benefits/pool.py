"""Donating and the Community Pool (G6): a member gives a unit held for them to the Community Pool instead of claiming it, a member whose saved choice is Donate has their units go on automatically, and donated units are held first for members a referral partner nominated and then for the others in the normal order. Everything moves through the ledger, and every step is off while `pool_enabled` in data/benefits.json is false (docs/VISION.md sections 4 and 8)."""

from collections import namedtuple

from django.db import transaction
from django.utils import timezone

from apps.rewards import choices

from . import config, engine, gate, ledger, referral
from .models import Offer, Reservation


def donates(user, st):
    """True when the member's saved choice for their level is Donate: their own pick for it, else Donate while their Donate my benefits switch is on."""
    if not config.pool_enabled():
        return False
    choice, _by_switch = choices.effective(
        choices.saved(user), choices.switch_is_on(user), st.level
    )
    return choice == choices.BenefitChoice.DONATE


def _refusal(user, hold, now):
    if not config.pool_enabled():
        return "pool_off"
    if hold.member_id != user.pk:
        return "not_yours"
    if hold.state != "held":
        return hold.state
    if now >= hold.expires_at:
        return "expired"
    return ""


def donate(user, hold, now=None, actor=None):
    """Give a unit held for the member to the Community Pool: (True, "") or (False, the reason). `actor` is the member's own tap, or None when the engine acts on their saved choice."""
    now = now or timezone.now()
    with transaction.atomic():
        offer = engine._locked(hold.offer_id)
        hold = Reservation.objects.get(pk=hold.pk)
        why = _refusal(user, hold, now)
        if why:
            return False, why
        hold.state, hold.finished_at = "donated", now
        hold.save(update_fields=["state", "finished_at"])
        ledger.move(offer, "donated", 1, reservation=hold, actor=actor, at=now)
        return True, ""


def donate_offer(user, offer, now=None):
    """The Donate button of an offer: donate the unit already held for this member, else hold one from the free pool and donate it in the same step. (reservation, "") or (None, the reason)."""
    now = now or timezone.now()
    if not config.pool_enabled():
        return None, "pool_off"
    with transaction.atomic():
        hold = Reservation.objects.filter(
            offer_id=offer.pk, member=user, state="held", expires_at__gt=now
        ).first()
        if hold is None:
            hold, why = engine.reserve(user, offer, now, actor=user)
            if hold is None:
                return None, why
        done, why = donate(user, hold, now, actor=user)
        if not done:
            transaction.set_rollback(True)
            return None, why
        hold.refresh_from_db()
        return hold, ""


def allocate_pool(offer, now=None, members=None):
    """Hold the Community Pool's units of one live offer: members with first access to donated units come first, then the others in the usual order, one unit each per run; a member never gets a unit they donated, and one who let a held unit of this offer expire is not offered another. Returns how many units were held."""
    now = now or timezone.now()
    offer = Offer.objects.select_related("business").get(pk=offer.pk)
    if offer.donated < 1 or offer.claim_mode == "open" or not config.pool_enabled():
        return 0
    first = referral.priority_ids(now)
    lapsed = set(offer.reservations.filter(state="expired").values_list("member", flat=True))
    ranked = []
    for user in engine.candidates(now) if members is None else members:
        if user.pk in lapsed:
            continue
        st, cnt = gate.standing(user, now), gate.counts(user, now)
        if not gate.refusal(st, offer, now, cnt, gate.taken(user, offer)):
            ranked.append((user.pk not in first, gate.member_key(st, cnt, offer), user))
    held = 0
    for _later, _key, user in sorted(ranked, key=lambda row: row[:2]):
        hold, why = engine.reserve(user, offer, now, source="donated")
        if hold is not None:
            held += 1
        elif why == "none_left":
            break
    return held


Donations = namedtuple("Donations", "waiting given helped back")
Donations.total = property(lambda self: sum(self))


def donations(user):
    """What a donor reads about their gifts, as counts: units waiting in the Community Pool, units given to a member who has not claimed yet, units that helped a member (claimed or used), and units that went back to the business because nobody used them. Never who."""
    mine = Reservation.objects.filter(member=user)
    passed = mine.filter(state="passed")
    helped = passed.filter(given_on__state__in=("claimed", "redeemed")).distinct().count()
    return Donations(
        waiting=mine.filter(state="donated").count(),
        given=passed.count() - helped,
        helped=helped,
        back=mine.filter(state="lapsed").count(),
    )
