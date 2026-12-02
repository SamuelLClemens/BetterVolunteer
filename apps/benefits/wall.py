"""What the pages of the benefit engine show (G4): an offer or a held unit as one card (the business's logo or name, the value in words, the dates on the business's clock), the wall and the For you section that group them, one plain sentence for every refusal, and why a wall is empty. It only reads: every rule stays in gate.py, engine.py and inventory.py."""

from dataclasses import dataclass, field
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _

from apps.bizpage import pictures
from apps.core import country
from apps.levels import services as levels

from . import config, gate

MAX_CARDS = 48  # the wall shows the best offers first and stops here
SYMBOLS = {"USD": "$", "ILS": "₪"}


def money(value, currency):
    """The value of one unit as people write it ($6, $6.50, ₪22); empty for a unit worth nothing."""
    if not value:
        return ""
    text = f"{value:,.2f}".removesuffix(".00")
    return f"{SYMBOLS[currency]}{text}" if currency in SYMBOLS else f"{text} {currency}"


def clock(business):
    """The clock a member reads a business's dates on: the first time zone of its country (apps/core/country.py), UTC for a country that has none."""
    try:
        return ZoneInfo(country.default_time_zone(business.country))
    except (KeyError, ValueError):
        return ZoneInfo("UTC")


def day_of(moment, business):
    """The calendar day of an end time on the business's clock: an offer that ends at midnight ends on the day before."""
    return (moment - timedelta(microseconds=1)).astimezone(clock(business)).date()


def logo_url(business):
    """The address of the business's logo, or "" when it has none or its pictures are not shown yet (slice BZ1: `apps.bizpage.pictures` is the one reader). This is the one place the wall asks; a chip with no logo shows the first letter of the name."""
    return pictures.logo_address(business)


@dataclass(frozen=True)
class Card:
    """One chip and its sheet: an offer the member may claim, or a unit held or claimed for them (`hold`)."""

    key: str  # the sheet's id on the page
    offer: object
    hold: object
    logo: str
    initial: str  # the round mark of a chip with no logo
    value: str
    until: str  # a held unit: when it goes back to the pool ("" for any other card), on the business's clock
    use_by: str  # the last day to use a claimed unit, on the business's clock


def card(offer, hold=None):
    business = offer.business
    held = hold is not None and hold.state == "held"
    return Card(
        key=f"h{hold.pk}" if hold is not None else f"o{offer.pk}",
        offer=offer,
        hold=hold,
        logo=logo_url(business),
        initial=business.name.strip()[:1] or "?",
        value=money(offer.value_per_unit, offer.currency),
        until=date_format(hold.expires_at.astimezone(clock(business)), "DATETIME_FORMAT")
        if held
        else "",
        use_by=date_format(day_of(offer.use_by, business), "DATE_FORMAT"),
    )


@dataclass(frozen=True)
class Row:
    """One of a business's own offers as the team reads it: its first, last and use-by day on the business's clock."""

    offer: object
    first: date
    last: date
    use_by: date


def rows(business, limit=50):
    """A business's offers, newest first. Only what the business set: no claim numbers (they wait for the report of slice G9, which hides any cell under 10 members)."""
    zone = clock(business)
    return [
        Row(
            offer,
            offer.starts_at.astimezone(zone).date(),
            day_of(offer.ends_at, business),
            day_of(offer.use_by, business),
        )
        for offer in business.offers.order_by("-created_at", "-pk")[:limit]
    ]


@dataclass(frozen=True)
class Wall:
    """The wall of one member: their held units first, then the offers they may claim now."""

    held: list = field(default_factory=list)
    open: list = field(default_factory=list)
    hidden: int = 0  # offers beyond MAX_CARDS
    empty: str = ""  # nothing to show: not_active, under_review, monthly_cap or none


@dataclass(frozen=True)
class ForYou:
    """The For you section of the Rewards page: held units, claimed units to show at the counter, and how many offers are open."""

    held: list
    vouchers: list
    open: int
    reason: str = ""  # when there is nothing to show: not_active, under_review, monthly_cap or none

    @property
    def note(self):
        """One sentence for a member who has nothing, unless they are simply caught up."""
        return sentence(self.reason) if self.reason not in ("", "none") else ""


def why_empty(user, now):
    """Why no offer is open to this member: not Active, hours under review, this month's claims used, or nothing fits right now."""
    st = gate.standing(user, now)
    if not st.active:
        return "not_active"
    if st.under_review:
        return "under_review"
    if gate.counts(user, now).month >= st.monthly_claims:
        return "monthly_cap"
    return "none"


def _open_offers(user, market, holds, now):
    """The offers the member may claim now, best first, except those they already hold a unit of."""
    kept = {hold.offer_id for hold in holds}
    return [offer for offer in gate.offers_for(user, market, now) if offer.pk not in kept]


def wall(user, market, now=None):
    now = now or timezone.now()
    holds = gate.held_for(user, now)
    offers = _open_offers(user, market, holds, now)
    shown = offers[:MAX_CARDS]
    return Wall(
        held=[card(hold.offer, hold) for hold in holds],
        open=[card(offer) for offer in shown],
        hidden=len(offers) - len(shown),
        empty="" if holds or offers else why_empty(user, now),
    )


def for_you(user, market, now=None):
    now = now or timezone.now()
    holds = gate.held_for(user, now)
    held = [card(hold.offer, hold) for hold in holds]
    vouchers = [card(unit.offer, unit) for unit in gate.vouchers_for(user, now)]
    count = len(_open_offers(user, market, holds, now))
    nothing = not (held or vouchers or count) and config.enabled()
    return ForYou(held, vouchers, count, why_empty(user, now) if nothing else "")


def sentence(reason, offer=None):
    """One plain sentence for a reason a claim was refused, as the member reads it. A reason not listed here gets the general sentence, so a new rule never shows a bare code."""
    level = offer.min_level if offer is not None else 0
    texts = {
        "off": _("Offers are closed at the moment."),
        "not_live": _("This offer has ended, or has not started yet."),
        "not_active": _(
            "Offers are for Active members: %(hours)s verified volunteer hours in the last %(days)s days."
        )
        % {"hours": levels.ACTIVE_HOURS, "days": levels.ACTIVE_WINDOW_DAYS},
        "under_review": _(
            "Some of your hours are being checked. Offers wait until a person has looked at them."
        ),
        "level": (
            _("This offer is for members at level %(level)s.")
            if offer is not None and offer.level_rule == "exact"
            else _("This offer opens at level %(level)s.")
        )
        % {"level": level},
        "area": _("This offer is for members in another area."),
        "own_business": _("You work for this business, so its offers are not for you."),
        "benefits_safe": _("Benefits-safe mode is on, so gift cards are not offered to you."),
        "early_access": _(
            "This offer opens for your level a little later. Higher levels see new offers first."
        ),
        "offer_limit": _("You have already claimed as many of this offer as it allows."),
        "monthly_cap": _(
            "You have claimed as many offers as your level allows this month. They start again on the 1st."
        ),
        "cash_cap": _("You have reached this year's limit for gift cards."),
        "none_left": _("Every unit of this offer has been claimed."),
        "minor": _("This offer is not open to members under 18."),
        "use_form": _("Claim this one from its own page, where you pick the size."),
        "expired": _("The time to claim the unit held for you has passed."),
        "not_yours": _("That unit is not held for you."),
        "pool_off": _("Donating is closed at the moment."),
        "own_donation": _("Every unit left was donated by you."),
    }
    return texts.get(reason) or _("Something stopped this claim. Nothing was claimed.")


def refusal(reason, offer):
    """The notice after a refused Claim: which offer, then why."""
    return _("We could not claim %(offer)s at %(business)s. %(why)s") % {
        "offer": offer.title,
        "business": offer.business.name,
        "why": sentence(reason, offer),
    }


def claimed(hold):
    """The notice after a Claim: which offer and the day to use it by."""
    offer = hold.offer
    return _("Claimed: %(offer)s at %(business)s. Show it at the counter by %(day)s.") % {
        "offer": offer.title,
        "business": offer.business.name,
        "day": card(offer, hold).use_by,
    }


def donated(hold):
    """The notice after a Donate: which offer, and where the unit went."""
    offer = hold.offer
    return _(
        "Donated: %(offer)s at %(business)s. It goes to the Community Pool for another member. Thank you."
    ) % {"offer": offer.title, "business": offer.business.name}


def donate_refusal(reason, offer):
    """The notice after a refused Donate: which offer, then why."""
    return _("We could not donate %(offer)s at %(business)s. %(why)s") % {
        "offer": offer.title,
        "business": offer.business.name,
        "why": sentence(reason, offer),
    }


def nomination_notice(row, action):
    """The notice after a member answers a nomination: what they now have and what the partner will do."""
    day = date_format(row.expires_at, "DATE_FORMAT")
    texts = {
        "accept": _(
            "Accepted. You have first access to the Community Pool until %(day)s. You can stop this here at any time."
        ),
        "decline": _("Declined. %(partner)s will not ask again."),
        "stop": _(
            "Stopped. You no longer have first access to the Community Pool, and %(partner)s will not ask again."
        ),
    }
    return texts[action] % {"day": day, "partner": row.partner.name}
