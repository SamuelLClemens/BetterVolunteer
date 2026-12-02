"""Who may receive a unit of an offer, and the For you lists (G5): Active, level, area, benefits-safe mode, hours under review, early access and the limits, each a named reason, read fresh for every decision (docs/VISION.md section 4)."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import timedelta
from functools import cache

from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.hours.models import HourAudit, HourEntry
from apps.levels import services as levels
from apps.orgs import metros
from apps.orgs.models import Membership
from apps.quests import minors
from apps.rewards import catalog

from . import config, referral
from .models import TAKEN, Offer, Preference, Reservation


@dataclass(frozen=True)
class Standing:
    """One member as the engine sees them at one moment, read from their hours, account and setting."""

    user: object
    level: int
    active: bool
    under_review: bool  # a waiting entry the check-in rules flagged for a person
    safe: bool  # benefits-safe mode
    home: tuple  # (country, metro id or "") of the account
    last: tuple  # (country, metro id or "") of the latest verified volunteer day
    early_hours: int
    monthly_claims: int  # 0 below the first fruit: no tier, no pool access
    recent_minutes: int  # verified minutes in the ranking window


@dataclass
class Counts:
    """A member's units that did not expire: this month, in the ranking window, cash-equivalent value this year by currency, and claimed units by category."""

    month: int = 0
    recent: int = 0
    cash_year: Counter = field(default_factory=Counter)
    categories: Counter = field(default_factory=Counter)


def _area(country, city):
    return (country or "", metros.metro_id_of(country or "", city))


def _tier(level):
    tiers = catalog.all_tiers()
    return tiers[level - 1] if 1 <= level <= len(tiers) else None


@cache
def widest_early_hours():
    """The largest early access of any level (data/rewards.json): how long an offer waits for members who have none."""
    return max(tier.early_hours for tier in catalog.all_tiers())


def standing(user, now):
    """Level and Active come from `levels.read` (verified hours only); the rest is this engine's own reading."""
    today = timezone.localdate(now)
    place, membership = levels.read(user, today)
    tier = _tier(place.level.number)
    verified = HourEntry.objects.filter(user=user, status="verified")
    since = today - timedelta(days=config.settings().recent_days)
    recent = verified.filter(worked_on__gte=since).aggregate(m=Sum("minutes"))["m"] or 0
    last = (
        verified.order_by("-worked_on", "-pk")
        .values_list("org__country", "event__city", "org__city")
        .first()
    )
    return Standing(
        user=user,
        level=place.level.number,
        active=membership.active,
        under_review=HourAudit.objects.filter(
            entry__user=user, entry__status="pending", action="flagged"
        ).exists(),
        safe=Preference.objects.filter(user=user, benefits_safe=True).exists(),
        home=_area(user.country, user.city),
        last=_area(last[0], last[1] or last[2]) if last else ("", ""),
        early_hours=tier.early_hours if tier else 0,
        monthly_claims=tier.monthly_claims if tier else 0,
        recent_minutes=recent,
    )


def counts(user, now):
    """One read of the member's units since the start of the year or of the ranking window, whichever is earlier (months and years on the site's clock, UTC)."""
    local = timezone.localtime(now)
    month_start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    year_start = month_start.replace(month=1)
    recent_start = now - timedelta(days=config.settings().recent_days)
    cash = config.settings().cash_kinds
    found = Counts()
    rows = Reservation.objects.filter(
        member=user, state__in=TAKEN, held_at__gte=min(year_start, recent_start)
    ).values_list(
        "held_at",
        "state",
        "offer__kind",
        "offer__value_per_unit",
        "offer__currency",
        "offer__categories",
    )
    for held_at, state, kind, value, currency, categories in rows:
        found.month += held_at >= month_start
        found.recent += held_at >= recent_start
        if kind in cash and held_at >= year_start:
            found.cash_year[currency] += value
        if state in ("claimed", "redeemed"):
            found.categories.update(categories or ())
    return found


def taken(user, offer):
    """Units of this offer the member holds or has had (their per-member limit counts these)."""
    return Reservation.objects.filter(member=user, offer=offer, state__in=TAKEN).count()


def live(offer, now):
    """True while an approved offer of an approved business is inside its dates."""
    return (
        offer.state == "approved"
        and offer.business.status == "approved"
        and offer.starts_at <= now < offer.ends_at
    )


def in_area(st, offer):
    """The member's home area or last volunteer area lies inside the offer's area: its metro, or the whole country of the business."""
    country = offer.business.country
    if offer.metro:
        return (country, offer.metro) in (st.home, st.last)
    return country in (st.home[0], st.last[0])


def opens_for(st, offer, cash=False):
    """When this member may first receive a unit: higher levels earlier (early_hours of data/rewards.json), counted from the start; the wait is at most half the offer's span, so every level gets a turn. A cash-equivalent kind has no early window: hours wait on item 561(c) (BZ6)."""
    if cash:
        return offer.starts_at
    wait = timedelta(hours=widest_early_hours() - st.early_hours)
    return offer.starts_at + min(wait, (offer.ends_at - offer.starts_at) / 2)


def cash_room(cnt, offer):
    """True when one more unit stays inside the member's yearly cash-equivalent cap (no cap set: no room at all)."""
    cap = config.settings().cash_cap(offer.currency)
    return cap is not None and cnt.cash_year[offer.currency] + offer.value_per_unit <= cap


def on_team(user, business):
    """True when the member works for the business: a team never receives its own business's units."""
    return Membership.objects.filter(user=user, org=business).exists()


def level_fails(level, offer):
    """True when the member's level is outside the offer's rule (BZ4): below the level, or, for "exact", not that level. A threshold on verified hours, never a price."""
    return level < offer.min_level or (offer.level_rule == "exact" and level != offer.min_level)


def refusal(st, offer, now, cnt, units_taken):
    """Why this member may not receive a unit of this offer now, or "" when they may (checked in this order; a check runs only when the ones before it passed)."""
    settings = config.settings()
    cash = offer.kind in settings.cash_kinds
    checks = (
        ("off", lambda: not settings.enabled),
        ("not_live", lambda: not live(offer, now)),
        ("not_active", lambda: not st.active),
        ("under_review", lambda: st.under_review),
        ("minor", lambda: (offer.claim_mode == "open" or cash) and minors.is_minor(st.user)),
        ("level", lambda: level_fails(st.level, offer)),
        ("area", lambda: not in_area(st, offer)),
        ("own_business", lambda: on_team(st.user, offer.business)),
        ("benefits_safe", lambda: cash and st.safe),
        ("early_access", lambda: offer.claim_mode != "open" and now < opens_for(st, offer, cash)),
        ("offer_limit", lambda: units_taken >= offer.per_member_limit),
        ("monthly_cap", lambda: cnt.month >= st.monthly_claims),
        ("cash_cap", lambda: cash and not cash_room(cnt, offer)),
    )
    return next((name for name, failed in checks if failed()), "")


def distance(st, offer):
    """0 when the offer's area holds the member's home, 1 when only their last volunteer area is inside it."""
    country = offer.business.country
    if offer.metro:
        return 0 if st.home == (country, offer.metro) else 1
    return 0 if st.home[0] == country else 1


def interest(cnt, offer):
    """Units the member claimed lately in the offer's categories (past claims show what they use)."""
    return sum(cnt.categories[category] for category in offer.categories)


def member_key(st, cnt, offer):
    """The allocation order, fixed and never random (docs/VISION.md 11.4): fewer benefits received in the window first (a cash kind stops there and takes the earlier account), then more verified minutes in it, then the higher level, then home area before last volunteer area, then more past claims in the offer's categories, then the earlier account."""
    if offer.kind in config.settings().cash_kinds:
        return (
            cnt.recent,
            st.user.pk,
        )  # BZ6: no hours in a cash kind's order until item 561(c) is answered
    return (
        cnt.recent,
        -st.recent_minutes,
        -st.level,
        distance(st, offer),
        -interest(cnt, offer),
        st.user.pk,
    )


def offer_key(st, cnt, offer):
    """The For you order for one member: offers in their home area first, then offers like the ones they claimed, then the one ending soonest."""
    return (distance(st, offer), -interest(cnt, offer), offer.ends_at, offer.pk)


def live_offers(market, now):
    """Approved offers of approved businesses in one market (M1: never the other country's), inside their dates."""
    return Offer.objects.filter(
        state="approved",
        business__status="approved",
        business__country=market,
        starts_at__lte=now,
        ends_at__gt=now,
    ).select_related("business__logo")  # the logo comes in the same query (BZ1)


def offers_for(user, market, now=None):
    """For you: live offers of this market the member may receive now with a unit free, best first; empty while the engine is off."""
    if not config.enabled():
        return []
    now = now or timezone.now()
    st, cnt = standing(user, now), counts(user, now)
    free = Q(pool__gt=0)
    if config.pool_enabled() and referral.is_priority(user, now):
        free |= Q(donated__gt=0)  # first access to the Community Pool (G6)
    offers = list(live_offers(market, now).filter(free))
    mine = dict(
        Reservation.objects.filter(member=user, offer__in=offers, state__in=TAKEN)
        .order_by()
        .values_list("offer")
        .annotate(n=Count("pk"))
    )
    fit = [o for o in offers if not refusal(st, o, now, cnt, mine.get(o.pk, 0))]
    return sorted(fit, key=lambda offer: offer_key(st, cnt, offer))


def held_for(user, now=None):
    """Units held for the member and waiting for Claim, soonest to expire first; empty while the engine is off."""
    if not config.enabled():
        return []
    rows = Reservation.objects.filter(
        member=user, state="held", expires_at__gt=now or timezone.now()
    )
    return list(rows.select_related("offer__business__logo").order_by("expires_at", "pk"))


def vouchers_for(user, now=None):
    """Claimed units the member can still use, soonest use-by first. Shown even while the engine is off: nothing claimed is lost."""
    rows = Reservation.objects.filter(
        Q(member=user, state="claimed") & Q(offer__use_by__gt=now or timezone.now())
    )
    return list(rows.select_related("offer__business__logo").order_by("offer__use_by", "pk"))


def set_benefits_safe(user, on):
    """Turn the member's benefits-safe mode on or off: their own choice, and nothing asks why."""
    preference, _made = Preference.objects.get_or_create(user=user)
    preference.benefits_safe = bool(on)
    preference.save(update_fields=["benefits_safe", "changed_at"])
    return preference
