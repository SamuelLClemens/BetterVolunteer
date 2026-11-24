"""The allocation engine (G5): each day an offer releases about its remaining units divided by its remaining days, free units are held for the best-ranked members who may receive one, a held unit not claimed in time returns to the pool, and units nobody used return to the business. Every step locks the offer row, checks again inside the lock and moves units only through the ledger, so a unit is never given twice (docs/VISION.md section 4)."""

import logging
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from apps.hours.models import HourEntry
from apps.levels import services as levels
from apps.orgs import services as orgs

from . import config, gate, ledger
from .models import Offer, Preference, Reservation

logger = logging.getLogger(__name__)


def _locked(offer_id):
    """The offer read again under its row lock (the business row is not locked)."""
    return Offer.objects.select_for_update(of=("self",)).select_related("business").get(pk=offer_id)


def _lock_member(user):
    """The member's own lock: one member's claims on different offers happen one after another, so their limits hold. Always taken before an offer's lock."""
    Preference.objects.get_or_create(user=user)
    Preference.objects.select_for_update().get(user=user)


def _last_day(offer):
    return timezone.localdate(offer.ends_at - timedelta(microseconds=1))


def release(offer, now=None):
    """Release today's share of an offer's stock into its pool: the stock divided by the days left (today included), rounded up, once a day. Returns the units released."""
    now = now or timezone.now()
    today = timezone.localdate(now)
    if not config.enabled():
        return 0
    with transaction.atomic():
        offer = _locked(offer.pk)
        if not gate.live(offer, now) or offer.stock == 0:
            return 0
        if offer.ledger.filter(kind="released", day=today).exists():
            return 0
        share = -(-offer.stock // ((_last_day(offer) - today).days + 1))
        ledger.move(offer, "released", share, day=today, at=now)
        return share


def reserve(user, offer, now=None, actor=None):
    """Hold one unit of the offer for this member: (reservation, "") or (None, the reason). Everything is checked again inside the locks, and the database refuses a pool below zero."""
    now = now or timezone.now()
    with transaction.atomic():
        _lock_member(user)
        offer = _locked(offer.pk)
        st, cnt = gate.standing(user, now), gate.counts(user, now)
        why = gate.refusal(st, offer, now, cnt, gate.taken(user, offer))
        if why:
            return None, why
        if offer.pool < 1:
            return None, "none_left"
        until = min(now + timedelta(hours=config.settings().hold_hours), offer.ends_at)
        try:
            with transaction.atomic():
                hold = Reservation.objects.create(
                    offer=offer, member=user, held_at=now, expires_at=until
                )
                ledger.move(offer, "reserved", 1, reservation=hold, actor=actor, at=now)
        except ledger.Overdrawn:
            logger.warning("offer %s: the balance check refused a hold", offer.pk)
            return None, "none_left"
        return hold, ""


def _claim_refusal(user, hold, now):
    if not config.enabled():
        return "off"
    if hold.member_id != user.pk:
        return "not_yours"
    if hold.state != "held":
        return hold.state
    if now >= hold.expires_at:
        return "expired"
    return ""


def claim(user, hold, now=None):
    """The member claims a unit held for them: (True, "") or (False, the reason)."""
    now = now or timezone.now()
    with transaction.atomic():
        offer = _locked(hold.offer_id)
        hold = Reservation.objects.get(pk=hold.pk)
        why = _claim_refusal(user, hold, now)
        if why:
            return False, why
        hold.state, hold.claimed_at = "claimed", now
        hold.save(update_fields=["state", "claimed_at"])
        ledger.move(offer, "claimed", 1, reservation=hold, actor=user, at=now)
        return True, ""


def claim_offer(user, offer, now=None):
    """The Claim button of an offer: claim the unit already held for this member, else hold one and claim it in the same step. (reservation, "") or (None, the reason)."""
    now = now or timezone.now()
    with transaction.atomic():
        hold = Reservation.objects.filter(
            offer_id=offer.pk, member=user, state="held", expires_at__gt=now
        ).first()
        if hold is None:
            hold, why = reserve(user, offer, now, actor=user)
            if hold is None:
                return None, why
        done, why = claim(user, hold, now)
        if not done:
            transaction.set_rollback(True)
            return None, why
        hold.refresh_from_db()
        return hold, ""


def redeem(user, hold, now=None):
    """A team member of the offer's business records a claimed unit as used, before its use-by time and never their own. Works while the engine is off, so nothing claimed is lost."""
    now = now or timezone.now()
    with transaction.atomic():
        offer = _locked(hold.offer_id)
        hold = Reservation.objects.get(pk=hold.pk)
        if orgs.role_of(user, offer.business) is None:
            return False, "not_team"
        if hold.member_id == user.pk:
            return False, "own"
        if hold.state != "claimed":
            return False, hold.state
        if now >= offer.use_by:
            return False, "too_late"
        hold.state, hold.finished_at, hold.finished_by = "redeemed", now, user
        hold.save(update_fields=["state", "finished_at", "finished_by"])
        ledger.move(offer, "redeemed", 1, reservation=hold, actor=user, at=now)
        return True, ""


def expire(now=None):
    """Return every held unit whose time ran out to its offer's pool (also while the engine is off). Returns how many."""
    now = now or timezone.now()
    done = 0
    due = Reservation.objects.filter(state="held", expires_at__lte=now)
    for pk, offer_id in list(due.values_list("pk", "offer_id")):
        with transaction.atomic():
            offer = _locked(offer_id)
            hold = Reservation.objects.get(pk=pk)
            if hold.state == "held" and hold.expires_at <= now:
                hold.state, hold.finished_at = "expired", now
                hold.save(update_fields=["state", "finished_at"])
                ledger.move(offer, "expired", 1, reservation=hold, at=now)
                done += 1
    return done


def close(now=None):
    """Give back to each business what nobody will use (also while the engine is off): an ended or withdrawn offer's stock and pool, and claimed units past the use-by time. Better Volunteer keeps nothing. Returns the units returned."""
    now = now or timezone.now()
    done = 0
    over = Offer.objects.filter(Q(state="approved", ends_at__lte=now) | Q(state="withdrawn"))
    for pk in list(over.filter(Q(stock__gt=0) | Q(pool__gt=0)).values_list("pk", flat=True)):
        with transaction.atomic():
            offer = _locked(pk)
            for bucket in ("stock", "pool"):
                units = getattr(offer, bucket)
                if units:
                    ledger.move(offer, "returned", units, source=bucket, at=now)
                    done += units
    unused = Reservation.objects.filter(state="claimed", offer__use_by__lte=now)
    for pk, offer_id in list(unused.values_list("pk", "offer_id")):
        with transaction.atomic():
            offer = _locked(offer_id)
            hold = Reservation.objects.get(pk=pk)
            if hold.state == "claimed" and offer.use_by <= now:
                hold.state, hold.finished_at = "returned", now
                hold.save(update_fields=["state", "finished_at"])
                ledger.move(offer, "returned", 1, source="claimed", reservation=hold, at=now)
                done += 1
    return done


def candidates(now):
    """Every Active member (8 verified hours inside the Active window): the only people the engine considers."""
    since = levels.window_start(timezone.localdate(now))
    active = (
        HourEntry.objects.filter(status="verified", worked_on__gte=since)
        .order_by()
        .values("user")
        .annotate(minutes=Sum("minutes"))
        .filter(minutes__gte=levels.ACTIVE_MINUTES)
        .values("user")
    )
    return get_user_model().objects.filter(pk__in=active, is_active=True).order_by("pk")


def allocate(offer, now=None, members=None):
    """Hold the free units of one live offer for the best-ranked members who may receive one, one unit each per run; a member who let a held unit of this offer expire is not offered it again. Returns how many units were held."""
    now = now or timezone.now()
    offer = Offer.objects.select_related("business").get(pk=offer.pk)
    if offer.pool < 1 or not config.enabled():
        return 0
    lapsed = set(offer.reservations.filter(state="expired").values_list("member", flat=True))
    ranked = []
    for user in candidates(now) if members is None else members:
        if user.pk in lapsed:
            continue
        st, cnt = gate.standing(user, now), gate.counts(user, now)
        if not gate.refusal(st, offer, now, cnt, gate.taken(user, offer)):
            ranked.append((gate.member_key(st, cnt, offer), user))
    held = 0
    for _key, user in sorted(ranked, key=lambda pair: pair[0]):
        hold, why = reserve(user, offer, now)
        if hold is not None:
            held += 1
        elif why == "none_left":
            break
    return held


def run(now=None):
    """The daily job: expire held units and return what nobody will use, then, with the engine on, release each live offer's share for today and hold units for members (soonest-ending offer first). Safe to run more than once a day."""
    now = now or timezone.now()
    report = {"on": config.enabled(), "expired": expire(now), "returned": close(now)}
    report.update(released=0, held=0)
    if report["on"]:
        members = list(candidates(now))
        offers = Offer.objects.filter(
            state="approved", business__status="approved", starts_at__lte=now, ends_at__gt=now
        ).order_by("ends_at", "pk")
        for offer in offers:
            report["released"] += release(offer, now)
            report["held"] += allocate(offer, now, members)
    return report
