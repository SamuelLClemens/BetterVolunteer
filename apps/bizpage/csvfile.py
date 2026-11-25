"""The growth numbers as a CSV (slice BZ3; item 168): the same figures the page shows, a hidden one as the words "Fewer than 10"; never a name, an address or a count under 10. UTF-8 with a byte order mark so a spreadsheet reads every language, and a cell that could run as a formula is made plain text."""

import codecs
import csv

from django.utils.translation import gettext as _

from apps.hours.report import plain


def write(out, business, report):
    """Write the report to `out` (a response)."""
    out.write(codecs.BOM_UTF8.decode("utf-8"))
    writer = csv.writer(out)
    writer.writerow([_("Growth numbers"), plain(business.name)])
    writer.writerow([_("From"), report.since.isoformat()])
    writer.writerow([_("To"), report.until.isoformat()])
    writer.writerow([])
    writer.writerow([_("Figure"), _("Value")])
    for title, rows in report.groups:
        writer.writerow([plain(title)])
        for row in rows:
            writer.writerow([plain(row.label), plain(row.cell.text)])
