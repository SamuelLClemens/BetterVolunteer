"""IRS Exempt Organizations Business Master File (H6): the group-ruling subordinates and churches that Publication 78 does not list. Only the EIN, name, city, state and the codes that decide are read; the street and care-of person never leave the file."""

import csv
import io
import os

from ..models import RegistryKind, RegistryStatus
from .base import Row, place

PAGE_URL = "https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf"
FILE_URL = "https://www.irs.gov/pub/irs-soi/eo{region}.csv"  # the four regional files together hold every record
REGIONS = (1, 2, 3, 4)
# The columns used, and nothing else: the file also has a street address and an in-care-of person's name (ICO), which are not read.
COLUMNS = (
    "EIN",
    "NAME",
    "CITY",
    "STATE",
    "SUBSECTION",
    "AFFILIATION",
    "DEDUCTIBILITY",
    "FOUNDATION",
    "STATUS",
)
# Codes from the IRS file description (eo-info.pdf, January 2026).
SECTION_501C3 = "03"  # subsection code: organizations described in section 501(c)(3)
UNCONDITIONAL = (
    "01"  # status code: unconditional exemption (revoked organizations are removed from the file)
)
DEDUCTIBLE = "1"  # deductibility code: contributions are deductible
PUBLIC_FOUNDATIONS = {  # foundation codes of publicly supported charities (never 00, 02, 03, 04 private or 09 suspense)
    "10", "11", "12", "13", "14", "15", "16", "17", "18", "21", "22", "23", "24", "25",
}  # fmt: skip
CHURCH = "10"  # foundation code: church 170(b)(1)(A)(i)
SUBORDINATE = "9"  # affiliation code: a subordinate in a group ruling


def kind_of(subsection, status, deductible, foundation, affiliation):
    """The kind of entry a record makes, or None. Kept: a current, deductible, publicly supported 501(c)(3) that is a church or a subordinate in a group ruling.

    Everything else is left out: Publication 78 already lists the independent public charities, and the table has to stay small.
    """
    if (
        subsection != SECTION_501C3
        or status != UNCONDITIONAL
        or deductible != DEDUCTIBLE
        or foundation not in PUBLIC_FOUNDATIONS
    ):
        return None
    if foundation == CHURCH:
        return RegistryKind.CHURCH
    return RegistryKind.GROUP_SUBORDINATE if affiliation == SUBORDINATE else None


def rows(lines):
    """Rows for every kept record of one BMF file, read line by line (a file holds up to 800,000 records)."""
    reader = csv.reader(lines)
    header = next(reader, None) or []
    missing = [name for name in COLUMNS if name not in header]
    if missing:
        raise ValueError(f"not the EO BMF layout: no column {', '.join(missing)}")
    at = [header.index(name) for name in COLUMNS]
    width = max(at) + 1
    for record in reader:
        if len(record) < width:
            continue
        ein, name, city, state, subsection, affiliation, deductible, foundation, status = (
            record[i].strip() for i in at
        )
        kind = kind_of(subsection, status, deductible, foundation, affiliation)
        if kind and name and len(ein) == 9 and ein.isdigit():
            yield Row(ein, name, place(city, state), RegistryStatus.ACTIVE, kind)


def _text(binary):
    return io.TextIOWrapper(binary, encoding="utf-8", errors="replace", newline="")


def fetch(adapter, path=None):
    """Rows from the BMF: a local copy when `path` is given (one CSV file, or a folder holding every regional file), otherwise the four regional downloads."""
    if path and os.path.isdir(path):
        paths = sorted(
            os.path.join(path, name) for name in os.listdir(path) if name.lower().endswith(".csv")
        )
    else:
        paths = [path] if path else []
    for local in paths:
        with open(local, "rb") as source:
            yield from rows(_text(source))
    if not paths:
        for region in REGIONS:
            with adapter.get(FILE_URL.format(region=region), timeout=900) as response:
                yield from rows(_text(response))
