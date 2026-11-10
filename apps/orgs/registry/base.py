"""Registry adapter interface: one small class per country (identifier shape, labels, where its official list comes from)."""

import re
import urllib.request
from dataclasses import dataclass

from django.conf import settings

from ..models import PUBLIC_KINDS, RegistryEntry, RegistryStatus
from . import gate, regions

USER_AGENT = "BetterVolunteer registry loader (https://bettervolunteer.org)"


class InvalidIdentifier(ValueError):
    """The text is not a valid identifier for this country; the message (translated) is meant for the person."""


def place(city, state):
    """ "City, ST" for a register that writes the city in capitals (a city already in mixed case is kept), cut to the column's size."""
    return ", ".join(part for part in (city.title() if city.isupper() else city, state) if part)[
        :80
    ]


@dataclass(frozen=True)
class Match:
    """What a lookup returns: the register's own words about one organization."""

    identifier: str
    name: str
    name_alt: str
    city: str
    status: str  # "active" or "inactive"
    kind: str  # "Public charity", "Registered association (amuta)", ...
    source: str = ""  # who published the list this entry came from (the attribution line)
    identifier_name: str = ""  # what the register calls the number of this kind of entry
    public: bool = False  # a school, library or local authority (L7): listed, but not a nonprofit that can be claimed


@dataclass(frozen=True)
class Row:
    """One organization read from a country's published list, ready to store."""

    identifier: str
    name: str
    city: str
    status: int  # RegistryStatus
    kind: int  # RegistryKind
    name_alt: str = ""


@dataclass(frozen=True)
class Source:
    """One published list a country's entries come from (H6): who publishes it, on what licence, and which kinds of entry it supplies.

    A load only adds, changes and removes the kinds its source supplies, so loading one list never touches another's rows.
    """

    key: str  # `load_registry US --source bmf`; the adapter's `fetch_<key>` reads it
    name: (
        str  # who publishes it: the attribution line on every entry it supplies (lazy, translated)
    )
    url: str  # where it is downloaded from
    licence: str  # the licence words, as docs/RESEARCH.md section 2 records them (English, for the people who run and review the load)
    kinds: tuple  # RegistryKind values this source supplies, and alone may change or remove
    replaces: tuple = ()  # kinds of another source this one may take over: its own word on the same number is better
    gate: str = ""  # the key in data/registry_lists.json that must be true before this list loads (L7); empty: always on
    shape: str = ""  # a regular expression for this list's identifiers when they are not the country's registration number


class RegistryAdapter:
    """Base for a country adapter. Add a country: subclass, fill in the class attributes, list its `sources`, write a `fetch_<key>` for each, register it in `__init__.py`."""

    country = ""  # ISO 3166-1 alpha-2: the key in `ADAPTERS`
    identifier_name = ""  # short name of the number, for example "EIN" (a lazy translated string)
    label = ""  # the form label (lazy, translated per language)
    help_text = ""  # one sentence under the box (lazy)
    error = ""  # what to say when the shape is wrong (lazy)
    source_name = ""  # who publishes the main list, shown as attribution (lazy)
    source_url = ""  # where the main list is downloaded from
    sources = ()  # every list loaded for this country, in the order they are loaded, the main one first (`Source`)
    number_names = {}  # RegistryKind -> what the number is called for that kind, when not `identifier_name` (lazy)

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

    @property
    def live_sources(self):
        """The lists that may load and be named: every list except a further open list that data/registry_lists.json has not switched on (L7)."""
        return tuple(found for found in self.sources if not found.gate or gate.is_on(found.gate))

    def is_listed(self, identifier):
        """True when the identifier has the shape of an entry of a list that is on: the registration number, or the number of a school, library or authority (L7)."""
        return self.is_valid(identifier) or any(
            found.shape and re.fullmatch(found.shape, identifier) for found in self.live_sources
        )

    def region(self, city):
        """The first level of the browse pages an entry's city falls under: the first letter of the city unless a country knows better (L7)."""
        return regions.letter_region(city)

    def region_label(self, code):
        """What the browse pages call a region."""
        return code

    def city_label(self, city):
        """What the browse pages call a city: the register's text."""
        return city

    def source(self, key=None):
        """The list with this key, or the main one when no key is given; raises KeyError for a key the country does not have."""
        if key is None:
            return self.sources[0]
        for found in self.sources:
            if found.key == key:
                return found
        raise KeyError(key)

    def source_for(self, kind):
        """The list that supplies entries of this kind (the main one for a kind no list names)."""
        return next((found for found in self.sources if kind in found.kinds), self.sources[0])

    def names(self, kind=None):
        """(attribution line, name of the number) for an entry of this kind, in the active language; with no kind, the attribution of every list."""
        if kind is None:
            return ", ".join(str(found.name) for found in self.live_sources), str(
                self.identifier_name
            )
        return str(self.source_for(kind).name), str(
            self.number_names.get(kind, self.identifier_name)
        )

    @property
    def source_names(self):
        """Every list this country's entries come from, in one line (the register check says a number was not found in them)."""
        return self.names()[0]

    def lookup(self, identifier):
        """The stored entry for a normalised identifier as a Match, or None. Adapters backed by an API may override this."""
        entry = RegistryEntry.objects.filter(country=self.country, identifier=identifier).first()
        if entry is None:
            return None
        source, identifier_name = self.names(entry.kind)
        return Match(
            identifier=entry.identifier,
            name=entry.name,
            name_alt=entry.name_alt,
            city=entry.city,
            status="active" if entry.status == RegistryStatus.ACTIVE else "inactive",
            kind=entry.get_kind_display(),
            source=source,
            identifier_name=identifier_name,
            public=entry.kind in PUBLIC_KINDS,
        )

    def fetch(self, path=None, source=None):
        """Yield a Row for every organization worth keeping from one list (the main one unless `source` names another), downloading the official list or reading `path`, a local copy."""
        return getattr(self, "fetch_" + self.source(source).key)(path)

    def get(self, url, timeout=120):
        """Open an https URL for download; adapters use it so every download shares one timeout and agent."""
        if not url.startswith("https://"):
            raise ValueError("registry downloads must use https")
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
        return urllib.request.urlopen(request, timeout=timeout)  # noqa: S310
