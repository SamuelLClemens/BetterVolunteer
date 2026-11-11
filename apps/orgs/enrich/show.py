"""What a page shows from `Enrichment` (R3): nothing while the switch is off or the row is hidden; on a claimed page the owner's own words and pictures come first and imported text only fills what the owner left blank."""

from django.urls import reverse

from ..models import Enrichment
from . import clean, run
from .config import settings

LABEL_KEYS = ("mission", "address", "phone", "email", "website", "programs")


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
        except Exception:  # noqa: BLE001  (a page never fails because a source did)
            fresh = None
        row = fresh or row
    return row


def view(row, *, org=None):
    """The dict a template shows, or None. `own` marks text the owner wrote (it is the page's own, not imported)."""
    if not settings().show or row is None or row.hidden or row.state == "empty":
        return None
    shown = {
        "mission": ""
        if (org and org.description) or clean.empty_mission(row.mission)
        else row.mission,
        "address": row.address,
        "phone": row.phone,
        "email": row.email,
        "website": row.website if not (org and org.website) else "",
        "programs": row.programs or [],
        "logo": _url(row.logo),
        "cover": _url(row.cover),
    }
    copied = row.images_from not in ("", run.KEPT)
    shown["images_from"] = row.images_from if copied and (shown["logo"] or shown["cover"]) else ""
    shown["sources"] = [s for s in row.sources.split(",") if s]
    shown["real"] = bool(
        shown["mission"]
        and (shown["address"] or shown["phone"] or shown["website"] or shown["programs"])
    )
    return shown


def indexable(shown):
    """An unclaimed page may be indexed only when its switch is on and it carries real content (a mission and something more)."""
    return bool(shown and settings().index_unclaimed and shown["real"])
