"""Registry adapter interface: one small class per country (identifier shape, labels, where its official list comes from)."""

import re
import urllib.request
from dataclasses import dataclass

from django.conf import settings

from ..models import RegistryEntry, RegistryStatus

USER_AGENT = "BetterVolunteer registry loader (https://bettervolunteer.org)"


class InvalidIdentifier(ValueError):
    """The text is not a valid identifier for this country; the message (translated) is meant for the person."""


@dataclass(frozen=True)
class Match:
    """What a lookup returns: the register's own words about one organization."""

    identifier: str
    name: str
    name_alt: str
    city: str
    status: str  # "active" or "inactive"
    kind: str  # "Public charity", "Registered association (amuta)", ...


@dataclass(frozen=True)
class Row:
    """One organization read from a country's published list, ready to store."""

    identifier: str
    name: str
    city: str
    status: int  # RegistryStatus
    kind: int  # RegistryKind
    name_alt: str = ""


class RegistryAdapter:
    """Base for a country adapter. Add a country: subclass, fill in the class attributes, write `fetch`, register it in `__init__.py`."""

    country = ""  # ISO 3166-1 alpha-2: the key in `ADAPTERS`
    identifier_name = ""  # short name of the number, for example "EIN" (a lazy translated string)
    label = ""  # the form label (lazy, translated per language)
    help_text = ""  # one sentence under the box (lazy)
    error = ""  # what to say when the shape is wrong (lazy)
    source_name = ""  # who publishes the list, shown as attribution (lazy)
    source_url = ""  # where `fetch` downloads from

    # --- Identifier: normalise, validate -----------------------------------------------------

    def normalise(self, raw):
        """The identifier as stored: separators and spaces removed. Not yet checked for validity."""
        return re.sub(r"[\s\-./]", "", str(raw or "")).strip()

    def is_valid(self, identifier):
        """True when the normalised identifier has this country's shape."""
        return bool(re.fullmatch(r"\d{9}", identifier))

    def clean(self, raw):
        """Normalise and validate in one step; raises InvalidIdentifier with a message for the person."""
        identifier = self.normalise(raw)
        if not self.is_valid(identifier):
            raise InvalidIdentifier(self.error)
        return identifier

    def mask(self, identifier):
        """The last four characters, the only part shown on a public page."""
        return identifier[-4:]

    # --- Lookup and loading -------------------------------------------------------------------

    @property
    def enabled(self):
        """Switched on in settings (`BV_REGISTRY_COUNTRIES`), so a country can be turned off without a release."""
        return self.country in settings.REGISTRY_COUNTRIES

    def lookup(self, identifier):
        """The stored entry for a normalised identifier as a Match, or None. Adapters backed by an API may override this."""
        entry = RegistryEntry.objects.filter(country=self.country, identifier=identifier).first()
        if entry is None:
            return None
        return Match(
            identifier=entry.identifier,
            name=entry.name,
            name_alt=entry.name_alt,
            city=entry.city,
            status="active" if entry.status == RegistryStatus.ACTIVE else "inactive",
            kind=entry.get_kind_display(),
        )

    def fetch(self, path=None):
        """Yield a Row for every organization worth keeping, downloading the official list (or reading `path`, a local copy)."""
        raise NotImplementedError

    def get(self, url, timeout=120):
        """Open an https URL for download; adapters use it so every download shares one timeout and agent."""
        if not url.startswith("https://"):
            raise ValueError("registry downloads must use https")
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
        return urllib.request.urlopen(request, timeout=timeout)  # noqa: S310
