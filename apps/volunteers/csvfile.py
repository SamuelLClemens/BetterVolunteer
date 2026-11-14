"""The volunteer list as a CSV (NP2): display names, counts and tags, never an email or a private note; verified minutes only while the hours report is open (legal item 13). A cell that could run as a formula is made plain text."""

import codecs
import csv

from django.utils.translation import gettext as _

from apps.hours.report import plain


def write(out, rows, hours=False):
    """Write the people to out (a response): UTF-8 with a byte order mark, so a spreadsheet reads Hebrew and Arabic."""
    out.write(codecs.BOM_UTF8.decode("utf-8"))
    writer = csv.writer(out)
    head = [
        _("Volunteer"),
        _("Signed up"),
        _("Came"),
        _("Did not come"),
        _("Next day"),
        _("Last came"),
        _("Tags"),
    ]
    writer.writerow(head + ([_("Verified minutes")] if hours else []))
    for person in rows:
        counts = person.counts
        line = [
            plain(person.user.display_name or _("Volunteer")),
            counts.days,
            counts.came,
            counts.missed,
            counts.next_on.isoformat() if counts.next_on else "",
            counts.last_on.isoformat() if counts.last_on else "",
            plain(", ".join(person.tags)),
        ]
        writer.writerow(line + ([counts.minutes] if hours else []))
