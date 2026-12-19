"""What a page shows from `Enrichment` (R3): nothing while the switch is off or the row is hidden; on a claimed page the owner's own words and pictures come first and imported text only fills what the owner left blank."""

import logging
from urllib.parse import urlsplit

from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from ..models import Enrichment
from . import clean, run, sources
from .config import settings

logger = logging.getLogger(__name__)

LABEL_KEYS = ("mission", "address", "phone", "email", "website", "programs")
# What each stored source key is called on the page, and where a reader can check it (N1).
SOURCE_NAMES = {
    "propublica": (
        _("ProPublica Nonprofit Explorer"),
        "https://projects.propublica.org/nonprofits/",
    ),
    "irs990": (
        _("IRS Form 990 filings"),
        "https://www.irs.gov/charities-non-profits/form-990-series-downloads",
    ),
    "datagov": (_("Registrar of Amutot on data.gov.il"), "https://data.gov.il/dataset/moj-amutot"),
}


def _url(image):
    return (
        reverse("media:image", args=[image.key])
        if image is not None and image.key and image.removed is None
        else ""
    )


def row_for(country, identifier, *, open_fetch=False, name=""):
    """The row of one register entry (country and number are both part of the key: M1), asking the sources once on first open when that switch is on."""
    row = (
        Enrichment.objects.filter(country=country, identifier=identifier)
        .select_related("logo", "cover")
        .first()
    )
    if open_fetch and settings().fetch_on_open and run.due(row) and run.allow_open_fetch():
        try:
            fresh = run.enrich(country, identifier, name)
        except Exception as error:  # noqa: BLE001  (a page never fails because a source did)
            logger.warning("enrichment fetch failed: %s", type(error).__name__)
            fresh = None
        row = fresh or row
    return row


def _named(row):
    """The row's sources as {name, url} in a stable order; the website visit is named by its host and has no link."""
    keys = [s for s in row.sources.split(",") if s]
    named = [
        {"name": SOURCE_NAMES[k][0], "url": SOURCE_NAMES[k][1]} for k in SOURCE_NAMES if k in keys
    ]
    if "website" in keys:
        host = (
            row.images_from
            if row.images_from not in ("", run.KEPT)
            else urlsplit(row.website).hostname or ""
        )
        named.append({"name": host or _("the nonprofit’s own website"), "url": ""})
    return named


def field_of_work(row, programs):
    """True when the programs list is a field of activity, not program lines: every Israeli row, and a US row holding only the NTEE category line a first open stores (a later 990 batch never replaces it, see run._merge)."""
    return row.country == "IL" or (len(programs) == 1 and programs[0] in sources.NTEE.values())


def view(row, *, org=None, extras=None):
    """The dict a template shows, or None. On a claimed page the owner's words and pictures win: imported text only fills what the owner left blank (`extras` is the NP1 public contact and banner)."""
    if not settings().show or row is None or row.hidden or row.state == "empty":
        return None
    own = extras or {}
    shown = {
        "mission": ""
        if (org and org.description) or clean.empty_mission(row.mission)
        else row.mission,
        "address": row.address,
        "phone": "" if own.get("phone") else row.phone,
        "email": "" if own.get("email") else row.email,
        "website": row.website if not (org and org.website) else "",
        "programs": row.programs or [],
        "logo": _url(row.logo),
        "cover": "" if own.get("banner") else _url(row.cover),
    }
    if own.get("logo"):
        shown["logo"] = ""
    copied = row.images_from not in ("", run.KEPT)
    shown["images_from"] = row.images_from if copied and (shown["logo"] or shown["cover"]) else ""
    shown["sources"] = [s for s in row.sources.split(",") if s]
    shown["named"] = _named(row)
    shown["checked"] = row.fetched_at
    shown["field"] = field_of_work(row, shown["programs"])
    shown["contact"] = bool(
        shown["address"] or shown["phone"] or shown["email"] or shown["website"]
    )
    shown["real"] = bool(
        shown["mission"]
        and (shown["address"] or shown["phone"] or shown["website"] or shown["programs"])
    )
    return shown


def indexable(shown):
    """An unclaimed page may be indexed only when its switch is on and it carries real content (a mission and something more)."""
    return bool(shown and settings().index_unclaimed and shown["real"])
