"""The causes a volunteer day can serve, read once from data/causes.json (labels are translated when shown)."""

import json
from functools import cache
from pathlib import Path

from django.utils.translation import gettext_lazy

SOURCE = Path(__file__).resolve().parent / "data" / "causes.json"


@cache
def _read():
    """The file's causes as (slug, English label), in file order."""
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    return tuple((item["slug"], item["label"]) for item in data["causes"])


def choices():
    """(slug, translated label) for forms and filters."""
    return [(slug, gettext_lazy(label)) for slug, label in _read()]


def label(slug):
    """The translated label of a cause, or "" for a slug that no longer exists."""
    return dict(choices()).get(slug, "")


def valid(slug):
    return slug in dict(_read())
