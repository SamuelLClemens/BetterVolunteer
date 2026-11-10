"""Israeli local authorities and educational institutions (L7), read from two data.gov.il datasets. Built and tested on made-up records; the lists load nothing until data/registry_lists.json switches them on (legal items 53 and 54)."""

import re

from ..models import RegistryKind, RegistryStatus
from .base import Row

AUTHORITIES_ID = "c4916937-f5d3-4295-a22e-88a1af5cde6a"  # dataset municipal-authorities, 259 rows on 2026-11-10 (National Digital Agency; licence "Other (Open)")
SCHOOLS_ID = "2055063b-93e8-4d6a-b2c5-c253d18c0cf6"  # dataset mosdot_edu, 34,898 active institutions on 2026-11-10 (Ministry of Education; licence not specified)
PAGE_URL = "https://data.gov.il/dataset/municipal-authorities"
SCHOOLS_PAGE_URL = "https://data.gov.il/dataset/mosdot_edu"
# Numbers get a letter in front so that no list can meet another's: an authority's code and an institution's symbol are both short numbers.
AUTHORITY_SHAPE = r"A\d{2,4}"
SCHOOL_SHAPE = r"S\d{4,6}"
# The only fields read (the dataset's own spelling). Coordinates are never read, and neither list holds a person.
AUTHORITY_FIELDS = ["LocalAuthorityCode", "LocalAuthorityName", "LocalAuthorityLongName"]
SCHOOL_FIELDS = ["SEMEL_MOSAD", "SHEM_MOSAD", "ISV_SHEM_ISHUV", "TEUR_STATUS"]
SCHOOL_ACTIVE = "פעיל"  # "active": the dataset holds only these today


def _text(record, field):
    return str(record.get(field) or "").strip()


def authority_rows(records):
    """Rows for the local authorities (cities, local councils, regional councils); the authority is the locality, so its name is also its city."""
    for record in records:
        code = _text(record, "LocalAuthorityCode")
        short = _text(record, "LocalAuthorityName")
        name = _text(record, "LocalAuthorityLongName") or short
        if not re.fullmatch(r"\d{2,4}", code) or not name:
            continue
        yield Row(
            "A" + code,
            name[:200],
            short[:80],
            RegistryStatus.ACTIVE,
            RegistryKind.LOCAL_AUTHORITY,
        )


def school_rows(records):
    """Rows for the active educational institutions (schools and kindergartens together: the dataset has no published type list); an institution that is not active is left out."""
    for record in records:
        number, name = _text(record, "SEMEL_MOSAD"), _text(record, "SHEM_MOSAD")
        if not re.fullmatch(r"\d{4,6}", number) or not name:
            continue
        if _text(record, "TEUR_STATUS") != SCHOOL_ACTIVE:
            continue
        yield Row(
            "S" + number,
            name[:200],
            _text(record, "ISV_SHEM_ISHUV")[:80],
            RegistryStatus.ACTIVE,
            RegistryKind.EDUCATION_INSTITUTION,
        )
