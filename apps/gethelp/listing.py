"""One listing as a page draws it (slice NP3): the service in plain words, the labels of its need, languages and accessibility in the reader's language, how to reach the nonprofit, the line that says who wrote it and that Better Volunteer checked nothing (legal item 91 (a)), and the day it was last changed."""

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from django.utils import timezone
from django.utils.translation import gettext as _

from . import config


@dataclass(frozen=True)
class Listing:
    id: int
    org: object  # the Organization
    need: str  # the label of its need
    name: str
    summary: str
    eligibility: str
    languages: tuple  # labels, in the order of the list in data/gethelp.json
    access: tuple
    phone: str
    phone_href: str
    email: str
    website: str
    site: str  # the host, as the link's text
    how_to_reach: str
    source: str  # "nonprofit" or "public"
    marking: str  # who wrote it, and that nobody at Better Volunteer checked it
    source_url: str
    updated_on: object  # a date
    stale: str  # the sentence for a listing unchanged for `stale_days`, else ""
    hidden: bool


def _marking(source):
    if source == "public":
        return _("From the nonprofit's public sources, not checked by Better Volunteer.")
    return _("Listed by the nonprofit, not checked by Better Volunteer.")


def _link(url):
    """An address a page may link to: http or https only. A value written by hand in the database or the admin is never trusted to be one."""
    return url if url.lower().startswith(("https://", "http://")) else ""


def build_many(rows, org=None, today=None):
    """Listings for `rows` (HelpService), in their order. Pass `org` when every row is its own, so no row asks the database for it."""
    current = config.settings()
    today = today or timezone.localdate()
    needs = {item.key: _(item.label) for item in current.needs}
    languages = {item.key: _(item.label) for item in current.languages}
    access = {item.key: _(item.label) for item in current.access}
    built = []
    for row in rows:
        updated_on = timezone.localdate(row.updated_at)
        old = (today - updated_on).days > current.stale_days
        website = _link(row.website)
        site = (urlsplit(website).hostname or "") if website else ""
        built.append(
            Listing(
                id=row.pk,
                org=org or row.org,
                need=needs.get(row.need, ""),
                name=row.name,
                summary=row.summary,
                eligibility=row.eligibility,
                languages=tuple(languages[key] for key in languages if key in row.languages),
                access=tuple(access[key] for key in access if key in row.access),
                phone=row.phone,
                phone_href=re.sub(r"[^0-9+]", "", row.phone),
                email=row.email,
                website=website,
                site=site,
                how_to_reach=row.how_to_reach,
                source=row.source,
                marking=_marking(row.source),
                source_url=_link(row.source_url),
                updated_on=updated_on,
                stale=_("Not updated for a long time. Check before you go.") if old else "",
                hidden=row.hidden,
            )
        )
    return built
