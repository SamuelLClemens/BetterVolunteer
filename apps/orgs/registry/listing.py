"""Unclaimed pages: search the loaded registers by name or number, say whether a register number is unclaimed, waiting for review or claimed, and prefill the claim form. `find_all` is the one search of the Log hours page (H1)."""

from itertools import chain, zip_longest

from django.db import OperationalError, connection, transaction
from django.db.models import Q

from ..models import Organization, RegistryClaim, RegistryEntry, RegistryStatus
from . import ADAPTERS, fold
from . import services as registry

MIN_CHARS = 3  # shorter text would match half the register
MAX_WORDS = 4
PAGE = 20  # results shown; one more is read to know whether there are more
EACH = 10  # entries shown from each register when both are searched at once (so the Hebrew names are not pushed out by the English ones)
JOINED = 10  # nonprofits that have joined, shown above the register entries
BUDGET_MS = 3000  # PostgreSQL only: a name that forces a long scan fails fast instead of holding a connection
NAME_MAX, CITY_MAX = 120, 80  # the Organization field sizes, as in views.new


class Slow(Exception):
    """The search used up its time budget."""


def countries():
    """The adapters whose list is switched on and loaded, in a fixed order: the countries a person can search."""
    return [adapter for adapter in ADAPTERS.values() if registry.adapter(adapter.country)]


def _words(text):
    return " ".join(str(text or "").split())


def _narrow(found, text, name, other):
    """`found` kept to rows where every typed word is in the `name` or `other` column (a dotted path for related ones).

    A word in Hebrew script is matched on the folded columns (final letters, quotes and the tilde ignored), so it
    can only match the Hebrew registers; every other word is a plain, case-blind `contains`.
    """
    words = text.split()[:MAX_WORDS]
    if any(fold.needs_fold(word) for word in words):
        found = found.annotate(folded_name=fold.folded(name), folded_other=fold.folded(other))
    for word in words:
        if fold.needs_fold(word):
            plain = fold.fold(word)
            if plain:
                found = found.filter(
                    Q(folded_name__contains=plain) | Q(folded_other__contains=plain)
                )
        else:
            found = found.filter(
                Q(**{f"{name}__icontains": word}) | Q(**{f"{other}__icontains": word})
            )
    return found


def _run(querysets, limit):
    """Each queryset's first `limit` rows, in one transaction with the time budget on PostgreSQL. Raises Slow when the database gives up."""
    try:
        with transaction.atomic():
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute(f"SET LOCAL statement_timeout = {BUDGET_MS}")
            return [list(found[:limit]) for found in querysets]
    except OperationalError as error:
        raise Slow from error


def _entries(country, text):
    """The entries of one register a text finds: the number typed, or every typed word, in name order. A country with no loaded list finds nothing."""
    adapter = registry.adapter(country)
    if adapter is None or len(text) < MIN_CHARS:
        return None
    found = RegistryEntry.objects.filter(country=country, status=RegistryStatus.ACTIVE)
    number = adapter.normalise(text)
    if adapter.is_listed(number):
        return found.filter(identifier=number)
    return _narrow(found, text, "name", "name_alt").order_by("name", "identifier")


def search(country, text):
    """Up to PAGE + 1 active entries of one country: the number typed, or every typed word found in the name or the other-language name, in name order.

    Returns an empty list for text shorter than MIN_CHARS. Raises Slow when the database gives up.
    """
    found = _entries(country, _words(text))
    return [] if found is None else _run([found], PAGE + 1)[0]


def joined(text):
    """The approved nonprofits a text finds: by their own name, by the names the register gave them (either language) or by their register number."""
    text = _words(text)
    found = Organization.objects.filter(kind="nonprofit", status="approved")
    numbers = Q()
    for adapter in countries():
        number = adapter.normalise(text)
        if adapter.is_valid(number):
            numbers |= Q(registry_claim__country=adapter.country, registry_claim__identifier=number)
    if numbers:
        return found.filter(numbers)
    own, official = "name", "registry_claim__official_name"
    words = text.split()[:MAX_WORDS]
    if any(fold.needs_fold(word) for word in words):
        found = found.annotate(
            folded_name=fold.folded(own),
            folded_official=fold.folded(official),
            folded_other=fold.folded("registry_claim__official_name_alt"),
        )
    for word in words:
        if fold.needs_fold(word):
            plain = fold.fold(word)
            if plain:
                found = found.filter(
                    Q(folded_name__contains=plain)
                    | Q(folded_official__contains=plain)
                    | Q(folded_other__contains=plain)
                )
        else:
            found = found.filter(
                Q(name__icontains=word)
                | Q(registry_claim__official_name__icontains=word)
                | Q(registry_claim__official_name_alt__icontains=word)
            )
    return found


def find_all(text):
    """One search for the Log hours page: (joined, entries, more, slow).

    `joined` are approved nonprofits; `entries` are active register entries nobody has claimed, taken from every
    loaded register in turn so that neither language crowds the other out; an entry an approved nonprofit
    has claimed shows as that nonprofit instead. `more` says some results were left out, `slow` that a register's
    search used up its time budget (what was found is still returned).
    """
    text = _words(text)
    if len(text) < MIN_CHARS:
        return [], [], False, False
    per_country, slow, more = [], False, False
    for adapter in countries():
        found = _entries(adapter.country, text)
        try:
            rows = _run([found], EACH + 1)[0] if found is not None else []
        except Slow:
            slow = True
            continue
        more = more or len(rows) > EACH
        per_country.append(rows[:EACH])
    entries = [row for row in chain.from_iterable(zip_longest(*per_country)) if row is not None]
    claimed = {
        (claim.country, claim.identifier): claim.org
        for claim in RegistryClaim.objects.filter(
            org__status="approved",
            org__kind="nonprofit",
            identifier__in=[row.identifier for row in entries],
        ).select_related("org")
    }
    try:
        orgs = _run([joined(text).order_by("name")], JOINED + 1)[0]
    except Slow:
        orgs, slow = [], True
    more = more or len(orgs) > JOINED
    orgs = orgs[:JOINED]
    for key in claimed:
        if claimed[key] not in orgs:
            orgs.append(claimed[key])
    return (
        orgs,
        [row for row in entries if (row.country, row.identifier) not in claimed],
        more,
        slow,
    )


def lookup(country, number):
    """(adapter, match) for a number that is an active entry of a loaded register, or None: the page of an unclaimed nonprofit and the hours reported at it both start here."""
    adapter = registry.adapter(str(country).upper())
    if adapter is None or not adapter.is_listed(adapter.normalise(number)):
        return None
    match = adapter.lookup(adapter.normalise(number))
    if match is None or match.status != "active":
        return None
    return adapter, match


def state(country, identifier):
    """("claimed", the organization), ("waiting", None) or ("unclaimed", None) for a register number.

    A rejected or closed organization no longer counts, so its number is unclaimed again.
    """
    open_claims = list(registry.claims(country, identifier).select_related("org"))
    for claim in open_claims:
        if claim.org.is_approved:
            return "claimed", claim.org
    return ("waiting", None) if open_claims else ("unclaimed", None)


def prefill(country, number):
    """The claim form's starting values for a listed organization (its number, official name and city), or {} when the number is not an active entry."""
    adapter = registry.adapter(country)
    if adapter is None or not adapter.is_valid(adapter.normalise(number)):
        return {}
    match = adapter.lookup(adapter.normalise(number))
    if match is None or match.status != "active":
        return {}
    return {
        "identifier": match.identifier,
        "name": match.name[:NAME_MAX],
        "city": match.city[:CITY_MAX],
    }
