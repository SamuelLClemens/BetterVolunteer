"""The sitemap (slices L4 and L4b): every public page in every live language, each with its versions in the other live languages and the default. A page that waits for its launch gate is listed once the gate is open in the default market; enriched unclaimed register pages are listed only while `index_unclaimed` is on (docs/LAUNCH.md D6 and the owner's decision of 2026-11-30); profiles, sign-in pages and the members' own pages are never listed. One file while everything fits in it, else an index of numbered files (`sitemap_register.py` reads the register in key ranges)."""

from itertools import chain, islice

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

from . import launch, markets, seo, sitemap_register
from .languages import live_languages

# The protocol's limits for one file: 50,000 URLs and 50 MB uncompressed. Each URL carries a link to every live language and the default, so
# a file also stops at MAX_BYTES (under the 50 MB, with room), counted with generous bytes for a URL's own markup and for one link.
MAX_ENTRIES = 50_000
MAX_BYTES = 45_000_000
URL_BYTES, LINK_BYTES = 120, 180
HEAD = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
)
INDEX_HEAD = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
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
    """The countries this host does not list: every other country in instance mode (CS1), the Israeli one on the United States host once its addresses redirect (CS3), and in two-market mode every country but the default market, because a crawler has no cookie and the sites are separate (M1)."""
    return (
        markets.others()
        or split.hidden()
        or tuple(code for code in markets.MARKETS if code != markets.default_market())
    )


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


def per_file():
    """How many pages one file holds: the URL limit divided by the live languages (every language of a page stays in one file), and the size limit by the bytes those URLs and their links need. Changes only when a language goes live."""
    count = len(live_languages())
    by_size = MAX_BYTES // (count * (URL_BYTES + (count + 1) * LINK_BYTES))
    return max(1, min(MAX_ENTRIES // count, by_size))


def _org_slugs():
    return (
        Organization.objects.filter(status="approved")
        .exclude(country__in=_skipped())  # CS1: an instance lists its own country only
        .order_by("pk")
        .values_list("slug", flat=True)
    )


def _days():
    days = Event.objects.filter(
        org__status="approved", status="published", ends_at__gt=timezone.now()
    ).exclude(country__in=_skipped())
    return days.order_by("pk").values_list("pk", flat=True)


def _jobs():
    return (
        jobs_services.visible()
        .exclude(country__in=_skipped())
        .order_by("pk")
        .values_list("pk", flat=True)
    )


def head_pages():
    """(URL name, arguments) of every page outside the register: the fixed pages, then the pages of approved organisations, then their open days that have not ended, then open job openings."""
    gates = launch.Gates(markets.default_market())
    for name, condition in PAGES:
        if _listed(condition, gates):
            yield name, None
    for slug in _org_slugs().iterator():
        yield "orgs:page", {"org": slug}
    for pk in _days().iterator():
        yield "events:detail", {"pk": pk}
    if jobs_config.enabled():  # J1: open openings of approved nonprofits
        for pk in _jobs().iterator():
            yield "jobs:detail", {"pk": pk}


def pages():
    """(URL name, arguments) of every page to list, the register pages last (streamed, never all in memory)."""
    return chain(head_pages(), sitemap_register.pages(_skipped()))


def _head_count():
    gates = launch.Gates(markets.default_market())
    count = sum(1 for _name, condition in PAGES if _listed(condition, gates))
    count += _org_slugs().count() + _days().count()
    return count + (_jobs().count() if jobs_config.enabled() else 0)


def _urlset(base, entries):
    """One file as XML, or None when no page of `entries` has an address. A URL name that does not exist yet is skipped, like a navigation item whose page is not built."""
    languages = live_languages()
    parts = [HEAD]
    for name, kwargs in entries:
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
    if len(parts) == 1:
        return None
    parts.append("</urlset>\n")
    return "".join(parts)


def _index(base, head_files, register_files):
    """The index: one line for each numbered file (`sitemap-pages-N.xml` for the head pages, `sitemap-register-N.xml` for a range of the register)."""
    names = [f"sitemap-pages-{n}.xml" for n in range(1, head_files + 1)]
    names += [f"sitemap-register-{n}.xml" for n in register_files]
    lines = "".join(f"<sitemap><loc>{escape(f'{base}/{name}')}</loc></sitemap>\n" for name in names)
    return INDEX_HEAD + lines + "</sitemapindex>\n"


def render(base):
    """`/sitemap.xml`: every page in one file while they fit in one (the common case), else the index of the numbered files, so that no page is ever cut off."""
    per, skipped = per_file(), _skipped()
    head, ranges = _head_count(), sitemap_register.ranges(skipped, per)
    if head <= per and len(ranges) <= 1:
        register = (
            sitemap_register.pages(skipped, (ranges[0] - 1) * per, ranges[0] * per)
            if ranges
            else ()
        )
        found = list(islice(chain(head_pages(), register), per + 1))
        if len(found) <= per:
            return _urlset(base, found)
    return _index(base, -(-head // per), ranges)


def render_child(base, family, number):
    """One numbered file: `pages` (the head pages, `per_file()` of them in each) or `register` (the register pages whose key lies in the number's range). None where there is nothing to list, which the view answers with 404."""
    per = per_file()
    start, end = (number - 1) * per, number * per
    if family == "pages":
        return _urlset(base, islice(head_pages(), start, end))
    return _urlset(base, sitemap_register.pages(_skipped(), start, end))
