"""Per-country data files (slice CS1, docs/MASTER-PLAN.md 6.2): data/countries/<cc>/<name>.json is read before data/<name>.json while BV_COUNTRY names this deploy's country; with it unset only the shared file is read, as before."""

import json
from functools import cache
from pathlib import Path

from django.conf import settings

ROOT = Path(__file__).resolve().parent.parent.parent / "data"


def path(name, country=None):
    """The file that holds `name`: the country's own when it exists, else the shared one. `country` defaults to the instance's (empty: no country)."""
    country = settings.BV_COUNTRY if country is None else country
    if country:
        own = ROOT / "countries" / country.lower() / f"{name}.json"
        if own.is_file():
            return own
    return ROOT / f"{name}.json"


@cache
def _read(file):
    return json.loads(Path(file).read_text(encoding="utf-8"))


def load(name, country=None):
    """The parsed file for `name` (a read-only value: callers copy before changing)."""
    return _read(str(path(name, country)))
