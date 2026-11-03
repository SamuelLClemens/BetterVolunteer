"""United States adapter: the EIN, checked against IRS Publication 78 (public charities eligible for deductible gifts) and the EO BMF (group-ruling subordinates and churches, H6)."""

import io
import shutil
import tempfile
import zipfile

from django.utils.translation import gettext_lazy as _

from ..models import RegistryKind, RegistryStatus
from . import bmf
from .base import RegistryAdapter, Row, Source, place

PUB78_URL = "https://apps.irs.gov/pub/epostcard/data-download-pub78.zip"
# Pub 78 lines: EIN|name|city|state|country|deductibility codes. Only code PC (public charity) is kept:
# private foundations (PF, POF), group parents and the like are left out to keep the table near 150 MB.
KEEP_CODES = {"PC"}


def parse_line(line):
    """A Row for one Pub 78 line, or None when the line is not a kept organization."""
    fields = line.rstrip("\r\n").split("|")
    if len(fields) != 6 or fields[5] not in KEEP_CODES:
        return None
    ein, name, city, state = fields[0], fields[1].strip(), fields[2].strip(), fields[3].strip()
    if len(ein) != 9 or not ein.isdigit() or not name:
        return None
    return Row(ein, name, place(city, state), RegistryStatus.ACTIVE, RegistryKind.PUBLIC_CHARITY)


SOURCES = (
    Source(
        "pub78",
        _("IRS Publication 78"),
        PUB78_URL,
        "No licence or use restriction stated (a US federal publication)",
        (RegistryKind.PUBLIC_CHARITY,),
        replaces=(RegistryKind.GROUP_SUBORDINATE, RegistryKind.CHURCH),
    ),
    Source(
        "bmf",
        _("IRS Exempt Organizations Business Master File"),
        bmf.PAGE_URL,
        "No licence or use restriction stated (a US federal publication)",
        (RegistryKind.GROUP_SUBORDINATE, RegistryKind.CHURCH),
    ),
)


class UnitedStatesAdapter(RegistryAdapter):
    country = "US"
    identifier_name = _("EIN")
    label = _("EIN (Employer Identification Number)")
    help_text = _(
        "Nine digits, with or without the dash, for example 12-3456789. It is on your IRS determination letter."
    )
    error = _("That does not look like an EIN. Use nine digits, for example 12-3456789.")
    source_name = _("IRS Publication 78")
    source_url = PUB78_URL
    sources = SOURCES

    def fetch_bmf(self, path=None):
        """Rows for the subordinates and churches of the EO BMF that Publication 78 lacks: a local copy when `path` is given, otherwise the IRS download."""
        return bmf.fetch(self, path)

    def fetch_pub78(self, path=None):
        """Rows from Publication 78: a local copy (zip or text) when `path` is given, otherwise the IRS download."""
        with (
            tempfile.TemporaryFile() as archive
        ):  # a zip needs a seekable file: a temp file, never the repository
            if path:
                with open(path, "rb") as source:
                    shutil.copyfileobj(source, archive)
            else:
                with self.get(PUB78_URL, timeout=300) as response:
                    shutil.copyfileobj(response, archive)
            archive.seek(0)
            if not zipfile.is_zipfile(archive):
                archive.seek(0)
                yield from self._rows(io.TextIOWrapper(archive, encoding="utf-8", errors="replace"))
                return
            with zipfile.ZipFile(archive) as bundle:
                for name in bundle.namelist():
                    with bundle.open(name) as member:
                        yield from self._rows(
                            io.TextIOWrapper(member, encoding="utf-8", errors="replace", newline="")
                        )

    @staticmethod
    def _rows(lines):
        for line in lines:
            row = parse_line(line)
            if row:
                yield row
