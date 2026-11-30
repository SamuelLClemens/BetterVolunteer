"""The register part of the sitemap (slices R3 and L4b): unclaimed register pages that carry imported content, read one primary-key range of the Enrichment table at a time, so that a file of the sitemap never needs more than its own rows and no page is cut off."""

from django.db.models import Exists, Max, OuterRef

from apps.orgs.enrich import show
from apps.orgs.enrich.config import settings as enrichment
from apps.orgs.models import Enrichment, RegistryClaim, RegistryEntry, RegistryStatus


def _candidates(skipped):
    """Enrichment rows that may be listed, decided by the database: not withdrawn, not empty, with a mission, of an active register entry that no approved organisation has claimed (a claimed page redirects). `show.indexable` is the last test, in Python, as the page itself applies it."""
    entry = RegistryEntry.objects.filter(
        country=OuterRef("country"),
        identifier=OuterRef("identifier"),
        status=RegistryStatus.ACTIVE,
    )
    claim = RegistryClaim.objects.filter(
        country=OuterRef("country"), identifier=OuterRef("identifier"), org__status="approved"
    )
    return (
        Enrichment.objects.filter(hidden=False)
        .exclude(country__in=skipped)
        .exclude(state="empty")
        .exclude(mission="")
        .filter(Exists(entry), ~Exists(claim))
    )


def pages(skipped, low=0, high=None):
    """(URL name, arguments) of each listed register page whose Enrichment key is above `low` and at most `high` (None: no upper end), in key order, streamed from the database. Nothing while `index_unclaimed` (data/enrichment.json) is off."""
    if not enrichment().index_unclaimed:
        return
    rows = _candidates(skipped).filter(pk__gt=low).select_related("logo", "cover").order_by("pk")
    if high is not None:
        rows = rows.filter(pk__lte=high)
    for row in rows.iterator():
        if show.indexable(show.view(row)):
            yield "orgs:listed", {"country": row.country, "number": row.identifier}


def ranges(skipped, width):
    """The numbers (from 1) of the key ranges, `width` keys each, that hold at least one candidate row. A number is the same for ever, whatever other ranges hold, so a file keeps its address. Empty while the switch is off."""
    if not enrichment().index_unclaimed:
        return []
    top = Enrichment.objects.aggregate(top=Max("pk"))["top"] or 0
    rows = _candidates(skipped)
    return [
        number
        for number in range(1, -(-top // width) + 1)
        if rows.filter(pk__gt=(number - 1) * width, pk__lte=number * width).exists()
    ]
