"""Unclaimed pages: search the loaded registers by name or number, say whether a register number is unclaimed, waiting for review or claimed, and prefill the claim form."""

from django.db import OperationalError, connection, transaction
from django.db.models import Q

from ..models import RegistryEntry, RegistryStatus
from . import ADAPTERS
from . import services as registry

MIN_CHARS = 3  # shorter text would match half the register
MAX_WORDS = 4
PAGE = 20  # results shown; one more is read to know whether there are more
BUDGET_MS = 3000  # PostgreSQL only: a name that forces a long scan fails fast instead of holding a connection
NAME_MAX, CITY_MAX = 120, 80  # the Organization field sizes, as in views.new


class Slow(Exception):
    """The search used up its time budget."""


def countries():
    """The adapters whose list is switched on and loaded, in a fixed order: the countries a person can search."""
    return [adapter for adapter in ADAPTERS.values() if registry.adapter(adapter.country)]


def search(country, text):
    """Up to PAGE + 1 active entries of one country: the number typed, or every typed word found in the name or the other-language name, in name order.

    Returns an empty list for text shorter than MIN_CHARS. Raises Slow when the database gives up.
    """
    adapter = registry.adapter(country)
    text = " ".join(str(text or "").split())
    if adapter is None or len(text) < MIN_CHARS:
        return []
    found = RegistryEntry.objects.filter(country=country, status=RegistryStatus.ACTIVE)
    number = adapter.normalise(text)
    if adapter.is_valid(number):
        found = found.filter(identifier=number)
    else:
        for word in text.split()[:MAX_WORDS]:
            found = found.filter(Q(name__icontains=word) | Q(name_alt__icontains=word))
        found = found.order_by("name", "identifier")
    try:
        with transaction.atomic():
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute(f"SET LOCAL statement_timeout = {BUDGET_MS}")
            return list(found[: PAGE + 1])
    except OperationalError as error:
        raise Slow from error


def lookup(country, number):
    """(adapter, match) for a number that is an active entry of a loaded register, or None: the page of an unclaimed nonprofit and the hours reported at it both start here."""
    adapter = registry.adapter(str(country).upper())
    if adapter is None or not adapter.is_valid(adapter.normalise(number)):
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
