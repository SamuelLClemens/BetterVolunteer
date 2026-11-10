"""US public schools and libraries (L7), read from the NCES school directory and the IMLS library system file. Built and tested on made-up files; the lists load nothing until data/registry_lists.json switches them on (legal items 51 and 52)."""

import csv
import io
import re
import shutil
import tempfile
import zipfile

from ..models import RegistryKind, RegistryStatus
from .base import Row, place

# Where each list is downloaded once it is approved. The files are re-issued every school or fiscal year under a new name:
# check the page (docs/RESEARCH.md section 7) and point these at the current file when the list is switched on.
SCHOOLS_URL = "https://nces.ed.gov/ccd/data/zip/ccd_sch_029_2526_w_0a_050626.zip"
LIBRARIES_URL = "https://www.imls.gov/sites/default/files/2026-06/pls_fy2024_csv.zip"
SCHOOL_ID = r"\d{12}"  # NCESSCH, read as text
LIBRARY_ID = (
    r"[A-Z0-9]{6}"  # FSCSKEY, two letters and four digits in every example the documentation gives
)
OPEN_SCHOOL = {
    "1",
    "3",
    "4",
    "5",
    "8",
}  # SY_STATUS: open, new, added, changed boundary or agency, reopened. Closed, inactive and future schools are left out.
# The only columns read. Street addresses, phone numbers and websites are never read.
SCHOOL_COLUMNS = ("NCESSCH", "SCH_NAME", "LCITY", "ST", "SY_STATUS")
LIBRARY_COLUMNS = ("FSCSKEY", "LIBNAME", "CITY", "STABR", "C_FSCS", "STATSTRU")


def _text(record, column):
    return str(record.get(column) or "").strip()


def school_rows(lines):
    """Rows for the open public schools of an NCES directory file (one record per school)."""
    for record in csv.DictReader(lines):
        number, name = _text(record, "NCESSCH"), _text(record, "SCH_NAME")
        if not re.fullmatch(SCHOOL_ID, number) or not name:
            continue
        if _text(record, "SY_STATUS") not in OPEN_SCHOOL:
            continue
        city = place(_text(record, "LCITY"), _text(record, "ST"))
        yield Row(number, name[:200], city, RegistryStatus.ACTIVE, RegistryKind.PUBLIC_SCHOOL)


def library_rows(lines):
    """Rows for the public library systems of an IMLS file (one record per system) that meet the federal-state definition and are not closed for the time being."""
    for record in csv.DictReader(lines):
        number, name = _text(record, "FSCSKEY"), _text(record, "LIBNAME")
        if not re.fullmatch(LIBRARY_ID, number) or not name:
            continue
        if _text(record, "C_FSCS") != "Y" or _text(record, "STATSTRU") == "23":
            continue
        city = place(_text(record, "CITY"), _text(record, "STABR"))
        yield Row(number, name[:200], city, RegistryStatus.ACTIVE, RegistryKind.PUBLIC_LIBRARY)


def lines(adapter, path, url):
    """The text lines of a list: a saved copy (csv, or a zip holding one) when `path` is given, otherwise the download of `url`."""
    with (
        tempfile.TemporaryFile() as archive
    ):  # a zip needs a seekable file: a temp file, never the repository
        if path:
            with open(path, "rb") as source:
                shutil.copyfileobj(source, archive)
        else:
            with adapter.get(url, timeout=300) as response:
                shutil.copyfileobj(response, archive)
        archive.seek(0)
        if not zipfile.is_zipfile(archive):
            archive.seek(0)
            yield from io.TextIOWrapper(archive, encoding="utf-8-sig", errors="replace", newline="")
            return
        with zipfile.ZipFile(archive) as bundle:
            names = [n for n in bundle.namelist() if n.lower().endswith((".csv", ".txt"))]
            if not names:
                raise ValueError("the archive holds no csv file")
            with bundle.open(names[0]) as member:
                yield from io.TextIOWrapper(
                    member, encoding="utf-8-sig", errors="replace", newline=""
                )
