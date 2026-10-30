"""What a business may say about itself when it takes the pledge, read once from apps/rewards/data/perks.json: its categories (labels are translated when shown) and the largest purchase a cashier may type."""

import json
from functools import cache
from pathlib import Path

from django.utils.translation import gettext_lazy

SOURCE = Path(__file__).resolve().parent / "data" / "perks.json"


@cache
def _read():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    categories = tuple((item["slug"], item["label"]) for item in data["categories"])
    if not categories or len({slug for slug, _label in categories}) != len(categories):
        raise ValueError("apps/rewards/data/perks.json: categories need distinct slugs")
    maximum = data["max_purchase"]
    if not isinstance(maximum, int) or maximum < 1:
        raise ValueError(
            "apps/rewards/data/perks.json: max_purchase is a whole number of at least 1"
        )
    return categories, maximum


def categories():
    """(slug, translated label) for the pledge form and the Perks filter, in file order."""
    return [(slug, gettext_lazy(label)) for slug, label in _read()[0]]


def label(slug):
    """The translated label of a category, or "" for a slug that no longer exists."""
    return dict(categories()).get(slug, "")


def valid(slug):
    return slug in dict(_read()[0])


def max_purchase():
    """The largest purchase total, in whole currency units, that Scan accepts."""
    return _read()[1]
