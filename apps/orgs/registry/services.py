"""Registry rules: is a country's list available, check a number, keep the match for the reviewer, flag conflicts and name differences, and decide the public badge."""

import difflib
import re
from dataclasses import dataclass

from django.utils.translation import gettext as _

from ..models import RegistryClaim, RegistryEntry
from . import adapter_for

OPEN = ("pending", "approved")  # organizations whose claim on a number still counts
LEGAL_WORDS = {  # left out when two names are compared: forms of company, not of identity
    "inc", "incorporated", "llc", "ltd", "corp", "corporation", "co", "the", "of", "and",
    "foundation", "association", "amuta", "ar", "ע", "ר", "עמותה", "ער",
}  # fmt: skip


@dataclass(frozen=True)
class Check:
    """The outcome of checking a registrant's number. `state` is empty when there is nothing to confirm."""

    adapter: object = None
    identifier: str = ""  # normalised
    match: object = None  # a base.Match, or None
    state: str = ""  # "", "matched", "inactive" or "unmatched"
    conflict: bool = False  # another organization has already given this number

    @property
    def asks(self):
        """True when the registrant must confirm (or give up) the number before the organization is registered."""
        return bool(self.state)


def adapter(country):
    """The adapter for the country when its lookups are switched on and its list has been loaded, otherwise None (manual review)."""
    candidate = adapter_for(country)
    if candidate and candidate.enabled and _loaded(country):
        return candidate
    return None


def _loaded(country):
    """True when the table holds any row for the country. The ordered LIMIT 1 walks the key index (0.1 ms on 1.3 million rows); a bare EXISTS scanned the heap (9 ms)."""
    first = (
        RegistryEntry.objects.filter(country=country)
        .order_by("identifier")
        .values_list("identifier")[:1]
    )
    return bool(first)


def check(country, kind, raw):
    """Look the number up. Businesses, countries without a loaded list and an empty box all mean: no check, manual review as before."""
    candidate = adapter(country) if kind == "nonprofit" else None
    if candidate is None or not str(raw or "").strip():
        return Check()
    identifier = candidate.clean(
        raw
    )  # raises InvalidIdentifier; the form has already checked the shape
    found = candidate.lookup(identifier)
    state = (
        "unmatched" if found is None else ("matched" if found.status == "active" else "inactive")
    )
    return Check(candidate, identifier, found, state, claims(country, identifier).exists())


def claims(country, identifier, exclude=None):
    """Registrations of organizations that still count (waiting or approved) and gave this number."""
    found = RegistryClaim.objects.filter(
        country=country, identifier=identifier, org__status__in=OPEN
    )
    return found.exclude(org=exclude) if exclude else found


def save_claim(org, result):
    """Keep what the registrant gave and what the register said, so the reviewer needs no second lookup."""
    match = result.match
    return RegistryClaim.objects.create(
        org=org,
        country=result.adapter.country,
        identifier=result.identifier,
        state=result.state,
        official_name=match.name if match else "",
        official_name_alt=match.name_alt if match else "",
        official_city=match.city if match else "",
    )


def in_conflict(org):
    """True when another waiting or approved organization has given the same number."""
    claim = getattr(org, "registry_claim", None)
    return bool(claim and claims(claim.country, claim.identifier, exclude=org).exists())


def _key(name):
    words = re.sub(r"[\W_]+", " ", str(name).casefold()).split()
    return " ".join(word for word in words if word not in LEGAL_WORDS)


def names_differ(org_name, claim):
    """True when the name the registrant typed is not, even roughly, the register's name (flag for the reviewer)."""
    mine = _key(org_name)
    for official in (claim.official_name, claim.official_name_alt):
        theirs = _key(official)
        if mine and theirs and (mine in theirs or theirs in mine):
            return False
        if difflib.SequenceMatcher(None, mine, theirs).ratio() >= 0.8:
            return False
    return bool(claim.official_name or claim.official_name_alt)


def flags(org, conflict=None):
    """Short phrases for the admin list: the match state, and `name differs` and `conflict` when they apply."""
    claim = getattr(org, "registry_claim", None)
    if claim is None:
        return []
    out = [claim.get_state_display()]
    if claim.state != "unmatched" and names_differ(org.name, claim):
        out.append(_("name differs"))
    if in_conflict(org) if conflict is None else conflict:
        out.append(_("another organization gave this number"))
    return out


def badge(org):
    """The quiet public line for a matched, approved nonprofit, or None. Never the whole number, and never while two organizations share it."""
    claim = getattr(org, "registry_claim", None)
    candidate = adapter_for(claim.country) if claim else None
    if (
        candidate is None
        or not org.is_approved
        or org.kind != "nonprofit"
        or claim.state != "matched"
        or claim.country != org.country
        or in_conflict(org)
    ):
        return None
    kind = (  # the list the entry came from names the source and the number (a company number is not an amuta number)
        RegistryEntry.objects.filter(country=claim.country, identifier=claim.identifier)
        .values_list("kind", flat=True)
        .first()
    )
    source, number_name = candidate.names(kind)
    text = _("Registered nonprofit (%(country)s %(name)s ending %(last)s)") % {
        "country": claim.country,
        "name": number_name,
        "last": candidate.mask(claim.identifier),
    }
    return {"text": text, "source": source}
