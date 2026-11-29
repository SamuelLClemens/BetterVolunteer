"""The sitemap (slice L4): every public page in every live language, each with its versions in the other live languages and the default. A page that waits for its launch gate is listed once the gate is open in the default market; unclaimed register pages, profiles and the members' own pages are never listed (docs/LAUNCH.md D3 and D6)."""

from django.conf import settings
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.html import escape
from django.utils.translation import override

from apps.bizpage import config as bizpage_config
from apps.countrysplit import redirects as split
from apps.events.models import Event
from apps.jobs import config as jobs_config
from apps.jobs import services as jobs_services
from apps.orgs.models import Organization

from . import launch, markets, seo
from .languages import live_languages

# The protocol's limit for one file; beyond it the sitemap needs an index of files.
MAX_ENTRIES = 50_000
HEAD = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
)
# The fixed public pages. Second item: what must hold for the page to be listed; None for always, the name of a launch gate
# (apps/core/launch.py, read for the default market because a crawler has no cookie), "invite_only" while sign-up is by invitation,
# "other_opportunities" once a switch of data/external-links.json or data/national-days.json is on, or "public:<name>" once that page of apps/pages/public.py is open.
PAGES = (
    ("pages:home", None),
    ("pages:nonprofits", None),
    ("pages:businesses", None),
    ("pages:other_opportunities", "other_opportunities"),
    ("pages:levels", None),
    ("pages:plans", None),
    ("pages:privacy", None),
    ("core:countries", None),  # CS4
    ("pages:about", "public:about"),
    ("pages:terms", "public:terms"),
    ("pages:accessibility", "public:accessibility"),
    ("pages:contact", "public:contact"),
    ("waitlist:join", "invite_only"),
    ("events:list", "days"),
    ("nearme:find", "days"),  # FD1: the Calendar address redirects to Find
    ("jobs:list", "jobs"),
    ("rewards:perks", "pledges"),
    ("bizpage:directory", "directory"),  # BZ1: while directory_enabled is on
    ("rewards:donate", "money"),
    ("measures:impact", None),  # DN1
)


def _skipped():
    """The countries this host does not list: every other country in instance mode (CS1), and the Israeli one on the United States host once its addresses redirect (CS3)."""
    return markets.others() or split.hidden()


def _listed(condition, gates):
    if condition is None:
        return True
    if condition == "invite_only":
        return settings.INVITE_ONLY
    if (
        condition == "other_opportunities"
    ):  # R1a: the page exists only while a switch in its data files is on
        from apps.pages import elsewhere

        return elsewhere.is_open()
    if condition.startswith("public:"):  # L6b: a page that waits for its data and sign-off
        from apps.pages import public

        return public.is_open(condition.removeprefix("public:"))
    if condition == "jobs":  # J1: only while the switch of data/jobs.json is on
        return jobs_config.enabled()
    if condition == "directory":  # BZ1: only while the switch of data/business_page.json is on
        return bizpage_config.settings().directory_enabled
    return getattr(gates, condition)


def _register_pages():
    """Unclaimed register pages that carry real imported content (R3), only while `index_unclaimed` is on: the same test the page itself uses to drop its noindex, minus the pages whose owner has claimed them (those redirect)."""
    from apps.orgs.enrich import show  # noqa: PLC0415
    from apps.orgs.enrich.config import settings as enrichment  # noqa: PLC0415
    from apps.orgs.models import (  # noqa: PLC0415
        Enrichment,
        RegistryClaim,
        RegistryEntry,
        RegistryStatus,
    )

    if not enrichment().index_unclaimed:
        return
    claimed = set(
        RegistryClaim.objects.filter(org__status="approved").values_list("country", "identifier")
    )
    active = set(
        RegistryEntry.objects.filter(
            identifier__in=Enrichment.objects.values("identifier"),
            status=RegistryStatus.ACTIVE,
        ).values_list("country", "identifier")
    )
    rows = (
        Enrichment.objects.filter(hidden=False)
        .exclude(country__in=_skipped())
        .exclude(state="empty")
        .exclude(mission="")
        .select_related("logo", "cover")
        .order_by("pk")
    )
    for row in rows.iterator():
        key = (row.country, row.identifier)
        if key in active and key not in claimed and show.indexable(show.view(row)):
            yield "orgs:listed", {"country": row.country, "number": row.identifier}


def pages():
    """(URL name, arguments) of every page to list: the fixed pages, then the pages of approved organisations, then their open days that have not ended."""
    gates = launch.Gates(markets.default_market())
    for name, condition in PAGES:
        if _listed(condition, gates):
            yield name, None
    for slug in (
        Organization.objects.filter(status="approved")
        .exclude(country__in=_skipped())  # CS1: an instance lists its own country only
        .order_by("pk")
        .values_list("slug", flat=True)
    ):
        yield "orgs:page", {"org": slug}
    yield from _register_pages()
    days = Event.objects.filter(
        org__status="approved", status="published", ends_at__gt=timezone.now()
    ).exclude(country__in=_skipped())
    for pk in days.order_by("pk").values_list("pk", flat=True):
        yield "events:detail", {"pk": pk}
    if jobs_config.enabled():  # J1: open openings of approved nonprofits
        for pk in (
            jobs_services.visible()
            .exclude(country__in=_skipped())
            .order_by("pk")
            .values_list("pk", flat=True)
        ):
            yield "jobs:detail", {"pk": pk}


def render(base):
    """The sitemap as XML. A URL name that does not exist yet is skipped, like a navigation item whose page is not built."""
    languages = live_languages()
    parts, count = [HEAD], 0
    for name, kwargs in pages():
        if count + len(languages) > MAX_ENTRIES:
            break
        try:
            versions = {}
            for code in languages:
                with override(code):
                    versions[code] = base + reverse(name, kwargs=kwargs)
        except NoReverseMatch:
            continue
        links = (
            "".join(
                f'<xhtml:link rel="alternate" hreflang="{seo.hreflang(code)}" href="{escape(url)}"/>'
                for code, url in versions.items()
            )
            + f'<xhtml:link rel="alternate" hreflang="x-default" href="{escape(versions[languages[0]])}"/>'
        )
        for url in versions.values():
            parts.append(f"<url><loc>{escape(url)}</loc>{links}</url>\n")
        count += len(languages)
    parts.append("</urlset>\n")
    return "".join(parts)
