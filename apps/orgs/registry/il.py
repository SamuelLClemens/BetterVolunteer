"""Israel adapter: the amuta registration number, checked against the Registrar of Amutot list on data.gov.il."""

import json
import re
import urllib.parse

from django.utils.translation import gettext_lazy as _

from ..models import RegistryKind, RegistryStatus
from .base import RegistryAdapter, Row

DATASTORE_URL = "https://data.gov.il/api/3/action/datastore_search"
RESOURCE_ID = "be5b7935-3922-45d4-9638-08871b17ec95"  # dataset moj-amutot, resource "amutot rows"
PAGE = 32000  # the most rows one call returns
# Hebrew column names of the resource: number, Hebrew name, English name, status, city. Nothing else is read.
FIELDS = ["מספר עמותה", "שם עמותה בעברית", "שם עמותה באנגלית", "סטטוס עמותה", "כתובת - ישוב"]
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

    def is_valid(self, identifier):
        return bool(re.fullmatch(r"[1-9]\d{8}", identifier)) and check_digit_ok(
            identifier
        )  # no register number starts with 0

    def fetch(self, path=None):
        """Rows from the registrar's list: a saved JSON copy when `path` is given, otherwise the data.gov.il API, page by page."""
        for record in self._records(path):
            number = str(record.get("מספר עמותה") or "")
            name = clean_text(record.get("שם עמותה בעברית"))
            if not name or not self.is_valid(number):
                continue
            status = (
                RegistryStatus.ACTIVE
                if record.get("סטטוס עמותה") in ACTIVE
                else RegistryStatus.INACTIVE
            )
            yield Row(
                number,
                name,
                clean_text(record.get("כתובת - ישוב"))[:80],
                status,
                RegistryKind.ASSOCIATION,
                clean_text(record.get("שם עמותה באנגלית")),
            )

    def _records(self, path):
        if path:
            with open(path, encoding="utf-8") as source:
                yield from json.load(source)
            return
        offset = 0
        while True:
            query = urllib.parse.urlencode(
                {
                    "resource_id": RESOURCE_ID,
                    "fields": ",".join(FIELDS),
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
