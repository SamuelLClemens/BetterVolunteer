"""What a discount total shows (BZ7): the stated terms to the public, and to the business team a figure "recorded so far", worked out on each read from the purchase totals its cashiers typed at Scan (G3) times the pledge's extra percent, and stored nowhere. The typed total is the bill before the discount, so the figure is the extra discount only (the base is not counted: owner question 578). It is recorded and stated, never verified; the team sees it only from 10 members (the floor) and never a figure per member; the public sees only Open or Fully used. No hours enter any number."""

from decimal import Decimal

from apps.benefits.wall import SYMBOLS, money
from apps.measures import rules
from apps.rewards.models import Redemption

from . import config

PEOPLE_FLOOR = rules.FLOOR


def shown(pledge):
    """Only an approved discount total, while its switch is on."""
    return config.discount_enabled() and pledge.kind == "discount_total"


def _text(minor, currency):
    return money(Decimal(minor) / 100, currency) or f"{SYMBOLS.get(currency, '')}0"


def recorded(pledge):
    """(extra discount in cents, members) from the amounts typed at Scan inside the pledge's dates, or (None, 0) when the pledge states no percent. Only a bill in the pledge's currency counts; a scan with no amount adds nothing."""
    if not pledge.extra_percent or not pledge.currency:
        return None, 0
    rows = Redemption.objects.filter(
        pledge__org=pledge.organization,
        purchase_cents__isnull=False,
        currency=pledge.currency,
        created_at__date__gte=pledge.starts_on or pledge.created_at.date(),
    )
    if pledge.ends_on:
        rows = rows.filter(created_at__date__lte=pledge.ends_on)
    bill = sum(rows.values_list("purchase_cents", flat=True))
    people = rows.exclude(user=None).values("user").distinct().count()
    return bill * pledge.extra_percent // 100, people


def used_up(pledge):
    """True once the recorded figure has reached the stated total (a pledge with no percent never does: nothing is recorded)."""
    cents, _people = recorded(pledge)
    return cents is not None and cents >= pledge.total_minor


def public_view(pledge):
    """The terms a member reads: the stated total, the optional percent and limit, the last day, and Open or Fully used; never a figure."""
    return {
        "total": _text(pledge.total_minor, pledge.currency),
        "extra_percent": pledge.extra_percent,
        "member_limit": (
            _text(pledge.member_limit_minor, pledge.currency) if pledge.member_limit_minor else ""
        ),
        "ends_on": pledge.ends_on,
        "used_up": used_up(pledge),
    }


def team_view(pledge):
    """What the business team sees: the stated total, "recorded so far" (a Cell: a value from 10 members, else the floor's words, or Not measured when no percent is stated) and whether the cap is reached, which asks the team to raise it, end it or keep honouring the base discount."""
    cents, people = recorded(pledge)
    if cents is None:
        cell = rules.absent()
    elif people < PEOPLE_FLOOR:
        cell = rules.count(people)  # "Fewer than 10": the floor's own words
    else:
        cell = rules.Cell(_text(cents, pledge.currency), "value")
    return {
        "total": _text(pledge.total_minor, pledge.currency),
        "recorded": cell,
        "cap_reached": cents is not None and cents >= pledge.total_minor,
    }
