"""Israel adapter: the registration number, checked against the Registrar of Amutot list (with its public-benefit companies) and the Registrar of Endowments, both on data.gov.il."""

import json
import re
import urllib.parse

from django.utils.translation import gettext_lazy as _

from ..models import RegistryKind, RegistryStatus
from . import il_public
from .base import RegistryAdapter, Row, Source

DATASTORE_URL = "https://data.gov.il/api/3/action/datastore_search"
RESOURCE_ID = "be5b7935-3922-45d4-9638-08871b17ec95"  # dataset moj-amutot, resource "amutot rows"
COMPANIES_ID = "85e40960-5426-4f4c-874f-2d1ec1b94609"  # the same dataset's list of public-benefit companies (last modified 2023-12-07)
ENDOWMENTS_ID = "f70898aa-9d47-47b2-b1bc-ec736b76bfe2"  # dataset hekdeshot (Registrar of Endowments), resource "general information"
ENDOWMENTS_PAGE = "https://data.gov.il/dataset/hekdeshot"
PAGE = 32000  # the most rows one call returns
# Hebrew column names of each resource, nothing else is read: number, Hebrew name, English name, status, city.
FIELDS = ["מספר עמותה", "שם עמותה בעברית", "שם עמותה באנגלית", "סטטוס עמותה", "כתובת - ישוב"]
COMPANY_FIELDS = ["מספר חלצ", "שם חלצ בעברית", "שם חלצ באנגלית", "סטטוס חלצ", "כתובת - ישוב"]
AMUTA_COLUMNS = (
    "שם עמותה באנגלית",
    "סטטוס עמותה",
)  # the other columns each resource has: English name, status (both give the city as FIELDS does)
COMPANY_COLUMNS = ("שם חלצ באנגלית", "סטטוס חלצ")
ENDOWMENT_FIELDS = [
    "מספר תיק",
    "שם הקדש",
    "סטטווס תיק",
]  # file number, name, status (the register's own spelling of "status")
ENDOWMENT_ACTIVE = {"פעיל"}
COMPANY_MARK = re.compile(
    r'(?<![א-ת])חל["״]?צ(?![א-ת])'
)  # "חל"צ", a public-benefit company, as the register writes it at the end of the name
ACTIVE = {
    "רשומה",
    "פעילה",
    "החייאה",
}  # registered, active, revived; every other status (struck off, dissolved, winding up, still registering) is not active


def check_digit_ok(number):
    """The Israeli identity-number check (alternate weights 1 and 2, digit sums, total divisible by 10); every registered amuta passes it."""
    total = 0
    for position, digit in enumerate(number):
        product = int(digit) * (1 + position % 2)
        total += product - 9 if product > 9 else product
    return total % 10 == 0


def clean_text(text):
    """The register writes a double quote and a comma both as a tilde: a tilde inside a word is a quote (ע~ר), before a space a comma."""
    text = re.sub(r"(?<=\S)~(?=\S)", '"', str(text or ""))
    return text.replace("~", ",").strip()


SOURCES = (
    Source(
        "amutot",
        _("Registrar of Amutot, Ministry of Justice (data.gov.il)"),
        DATASTORE_URL,
        "Other (Open): the general data.gov.il licence (read 2026-10-30), for the amutot and the public-benefit companies of dataset moj-amutot",
        (RegistryKind.ASSOCIATION, RegistryKind.COMPANY),
    ),
    Source(
        "endowments",
        _(
            "Registrar of Endowments, Ministry of Justice (data.gov.il), Creative Commons Attribution"
        ),
        ENDOWMENTS_PAGE,
        "Creative Commons Attribution (cc-by; read 2026-10-30): the source must be named",
        (RegistryKind.ENDOWMENT,),
    ),
    Source(
        "il_authorities",
        _("National Digital Agency, local authorities (data.gov.il)"),
        il_public.PAGE_URL,
        "Other (Open): the general data.gov.il licence (read 2026-11-10); OFF until legal item 53 is answered and data/registry_lists.json says so",
        (RegistryKind.LOCAL_AUTHORITY,),
        gate="il_authorities",
        shape=il_public.AUTHORITY_SHAPE,
    ),
    Source(
        "il_schools",
        _("Ministry of Education, educational institutions (data.gov.il)"),
        il_public.SCHOOLS_PAGE_URL,
        "Licence not specified on the dataset (read 2026-11-10): the general data.gov.il licence may not apply; OFF until legal item 54 is answered and data/registry_lists.json says so",
        (RegistryKind.EDUCATION_INSTITUTION,),
        gate="il_schools",
        shape=il_public.SCHOOL_SHAPE,
    ),
)


class IsraelAdapter(RegistryAdapter):
    country = "IL"
    identifier_name = _("amuta number")
    label = _("Amuta registration number")
    help_text = _(
        "Nine digits, with or without dashes, for example 58-012345-6. It is on your certificate from the Registrar of Amutot."
    )
    error = _("That does not look like an amuta number. Use nine digits, for example 58-012345-6.")
    source_name = _("Registrar of Amutot, Ministry of Justice (data.gov.il)")
    source_url = DATASTORE_URL
    sources = SOURCES
    number_names = {
        RegistryKind.COMPANY: _("company number"),
        RegistryKind.ENDOWMENT: _("endowment file number"),
        RegistryKind.LOCAL_AUTHORITY: _("authority code"),
        RegistryKind.EDUCATION_INSTITUTION: _("institution symbol"),
    }

    def fetch_il_authorities(self, path=None):
        """Rows for the local authorities (a saved JSON list when `path` is given, otherwise the data.gov.il API). Loads only when switched on."""
        records = self._records(il_public.AUTHORITIES_ID, il_public.AUTHORITY_FIELDS, path)
        return il_public.authority_rows(records)

    def fetch_il_schools(self, path=None):
        """Rows for the active educational institutions (a saved JSON list when `path` is given, otherwise the data.gov.il API). Loads only when switched on."""
        records = self._records(il_public.SCHOOLS_ID, il_public.SCHOOL_FIELDS, path)
        return il_public.school_rows(records)

    def is_valid(self, identifier):
        return bool(re.fullmatch(r"[1-9]\d{8}", identifier)) and check_digit_ok(
            identifier
        )  # no register number starts with 0

    def fetch_amutot(self, path=None):
        """Rows from the Registrar's lists: the amutot, with the public-benefit companies among them marked as such and any company only the companies list has.

        `path` is a saved copy: a JSON list of amutot records, or {"amutot": [...], "companies": [...]}.
        The amutot resource is newer (weekly) than the companies resource (2023-12-07), so where both hold a number the amutot resource's name and status win and the companies list only says what kind it is.
        """
        amutot, companies = self._lists(path)
        known = {
            number: record
            for record in companies
            if self.is_valid(number := str(record.get("מספר חלצ") or ""))
        }
        seen = set()
        for record in amutot:
            number = str(record.get("מספר עמותה") or "")
            name = clean_text(record.get("שם עמותה בעברית"))
            if not name or not self.is_valid(number):
                continue
            seen.add(number)
            kind = (
                RegistryKind.COMPANY
                if number in known or COMPANY_MARK.search(name)
                else RegistryKind.ASSOCIATION
            )
            yield self._row(number, name, record, kind, AMUTA_COLUMNS)
        for number, record in known.items():
            name = clean_text(record.get("שם חלצ בעברית"))
            if name and number not in seen:
                yield self._row(number, name, record, RegistryKind.COMPANY, COMPANY_COLUMNS)

    def fetch_endowments(self, path=None):
        """Rows from the Registrar of Endowments' list (number, name, status; the register gives no city). `path` is a saved JSON list of its records."""
        for record in self._records(ENDOWMENTS_ID, ENDOWMENT_FIELDS, path):
            number = str(record.get("מספר תיק") or "").strip()
            name = clean_text(record.get("שם הקדש"))[:200]
            if not name or not self.is_valid(number):
                continue
            status = (
                RegistryStatus.ACTIVE
                if record.get("סטטווס תיק") in ENDOWMENT_ACTIVE
                else RegistryStatus.INACTIVE
            )
            yield Row(number, name, "", status, RegistryKind.ENDOWMENT)

    @staticmethod
    def _row(number, name, record, kind, columns):
        alt, status = columns
        return Row(
            number,
            name[:200],
            clean_text(record.get("כתובת - ישוב"))[:80],
            RegistryStatus.ACTIVE if record.get(status) in ACTIVE else RegistryStatus.INACTIVE,
            kind,
            clean_text(record.get(alt))[:200],
        )

    def _lists(self, path):
        """(amutot records, companies records): from a saved copy when `path` is given, otherwise from the API."""
        if not path:
            companies = list(self._records(COMPANIES_ID, COMPANY_FIELDS))
            return self._records(RESOURCE_ID, FIELDS), companies
        with open(path, encoding="utf-8") as source:
            saved = json.load(source)
        if isinstance(saved, dict):
            return saved.get("amutot", []), saved.get("companies", [])
        return saved, []

    def _records(self, resource, fields, path=None):
        if path:
            with open(path, encoding="utf-8") as source:
                yield from json.load(source)
            return
        offset = 0
        while True:
            query = urllib.parse.urlencode(
                {
                    "resource_id": resource,
                    "fields": ",".join(fields),
                    "limit": PAGE,
                    "offset": offset,
                    "include_total": "false",
                }
            )
            with self.get(f"{DATASTORE_URL}?{query}", timeout=180) as response:
                records = json.load(response)["result"]["records"]
            yield from records
            if len(records) < PAGE:
                return
            offset += len(records)
