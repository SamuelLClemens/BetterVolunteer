"""The sponsorship plans, read once from data/plans.json: numbers and kinds only; the words are built and translated in the templates."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from django.utils import numberformat
from django.utils.formats import get_format
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

SOURCE = Path(__file__).resolve().parent.parent.parent / "data" / "plans.json"
COLOURS = (
    "slate",
    "blue",
    "green",
    "orange",
)  # colour roles of the owner mock-up: tokens --plan-<colour> in static/css/tokens.css
PERIODS = ("month", "year")
NAMES = {  # the plan names, translated (the file keeps the English names)
    "starter": _("Starter"),
    "basic": _("Basic"),
    "pro": _("Pro"),
    "ultimate": _("Ultimate"),
}
STAR_STEP = 26  # one star's width in the drawing's own units (the star itself is 24 wide)
MAX_STARS = 5


def grouped(number):
    """A whole number in groups of three with the language's own separator, as one unit. Django leaves Hebrew and Arabic ungrouped, so the grouping is set here."""
    text = numberformat.format(
        number, get_format("DECIMAL_SEPARATOR"), 0, 3, get_format("THOUSAND_SEPARATOR"), True
    )
    return format_html("<bdi>{}</bdi>", text)


@dataclass(frozen=True)
class Span:
    low: int
    high: int

    @property
    def low_text(self):
        return grouped(self.low)

    @property
    def high_text(self):
        return grouped(self.high)


@dataclass(frozen=True)
class Price:
    amount: int
    currency: str  # a three-letter code, such as USD or ILS
    period: str  # one of PERIODS

    @property
    def amount_text(self):
        return grouped(self.amount)


@dataclass(frozen=True)
class Plan:
    key: str  # stored with a business's choice, so never rename one
    title: str  # the English name from the file
    colour: str  # one of COLOURS
    stars: int
    price: Price | None  # None until the founder sets it: the page says it is agreed when you join
    discount: Span  # percent off for members, lowest to highest
    gift_cards: Span | None  # None: no gift cards
    posts_per_month: int
    free_backup: bool

    @property
    def name(self):
        """The plan name in the active language."""
        return str(NAMES.get(self.key, self.title))

    @property
    def star_offsets(self):
        """Where each star of the drawing starts."""
        return tuple(step * STAR_STEP for step in range(self.stars))

    @property
    def star_width(self):
        return self.stars * STAR_STEP

    @property
    def discount_low(self):
        """The percent as one unit (a right-to-left line cannot split the sign from the number)."""
        return format_html("<bdi>{}%</bdi>", self.discount.low)

    @property
    def discount_high(self):
        return format_html("<bdi>{}%</bdi>", self.discount.high)


def _span(item, where):
    low, high = item["from"], item["to"]
    if not (isinstance(low, int) and isinstance(high, int) and 0 <= low <= high):
        raise ValueError(f"data/plans.json: {where} needs whole numbers from <= to, got {item}")
    return Span(low, high)


def _price(item, where):
    if item is None:
        return None
    amount, currency, period = item["amount"], item["currency"], item["period"]
    if not (isinstance(amount, int) and amount > 0 and period in PERIODS):
        raise ValueError(f"data/plans.json: {where} price needs a positive amount and a period")
    if not (isinstance(currency, str) and len(currency) == 3 and currency.isupper()):
        raise ValueError(f"data/plans.json: {where} price needs a three-letter currency code")
    return Price(amount, currency, period)


def _plan(item):
    key = item["key"]
    where = f"plan {key}"
    if item["colour"] not in COLOURS:
        raise ValueError(f"data/plans.json: {where} has unknown colour {item['colour']}")
    stars = item["stars"]
    if not (isinstance(stars, int) and 1 <= stars <= MAX_STARS):
        raise ValueError(f"data/plans.json: {where} needs 1 to {MAX_STARS} stars")
    posts = item["posts_per_month"]
    if not (isinstance(posts, int) and posts >= 0):
        raise ValueError(f"data/plans.json: {where} needs a whole number of posts")
    discount = _span(item["discount"], f"{where} discount")
    if discount.high > 100:
        raise ValueError(f"data/plans.json: {where} discount is over 100 percent")
    gifts = item["gift_cards"]
    return Plan(
        key=key,
        title=item["name"],
        colour=item["colour"],
        stars=stars,
        price=_price(item["price"], where),
        discount=discount,
        gift_cards=_span(gifts, f"{where} gift cards") if gifts else None,
        posts_per_month=posts,
        free_backup=bool(item["free_backup"]),
    )


@cache
def launch_notice():
    """True while the page should say that no business has joined yet and nothing can be redeemed (a switch in the file)."""
    value = json.loads(SOURCE.read_text(encoding="utf-8"))["launch_notice"]
    if not isinstance(value, bool):
        raise ValueError("data/plans.json: launch_notice must be true or false")
    return value


@cache
def all_plans():
    """The plans in the order of the file (smallest first)."""
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    plans = tuple(_plan(item) for item in data["plans"])
    if len({plan.key for plan in plans}) != len(plans):
        raise ValueError("data/plans.json: a plan key appears twice")
    return plans


def prices_exist():
    """True once the founder has put a price on any plan. Until then the plans page shows the founding-partner offer instead of the four plans (slice L6a); the file and every rule stay."""
    return any(plan.price for plan in all_plans())


def get(key):
    """The plan with this key, or None (a key that is not in the file, such as an old choice)."""
    return next((plan for plan in all_plans() if plan.key == key), None)


def ad_free_fee():
    """The ad-free fee from data/plans.json as a Price, or None while its price is null (legal items 8, 12 and 66 to 69)."""
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return _price(data.get("ad_free", {}).get("price"), "ad_free")
