"""The nonprofit logos on a list of day cards (BV-UI-R5): one query for the matched register claims and one for the stored logos, then only what the nonprofit's own page would show (switch on, row not hidden, picture not removed)."""

from ..models import Enrichment, RegistryClaim
from . import show
from .config import settings


def attach(events):
    """Set `event.org.card_logo` on each event: the logo's address, or "" when there is none to show."""
    events = list(events)
    for event in events:
        event.org.card_logo = ""
    if not events or not settings().show:
        return
    claims = {
        claim.org_id: (claim.country, claim.identifier)
        for claim in RegistryClaim.objects.filter(
            org_id__in={event.org_id for event in events}, state="matched", org__kind="nonprofit"
        )
    }
    if not claims:
        return
    rows = Enrichment.objects.filter(
        identifier__in={number for _country, number in claims.values()}, logo__isnull=False
    ).select_related("logo")
    urls = {
        (row.country, row.identifier): show._url(row.logo)  # noqa: SLF001  (the one reader of a picture's address)
        for row in rows
        if not row.hidden and row.state != "empty"
    }
    for event in events:
        event.org.card_logo = urls.get(claims.get(event.org_id), "")
