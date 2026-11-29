"""Part of "Download my data" (slice JR1): the member's journal entries (words, audience, the day and nonprofit they are tied to, and how many photos), and the reports they sent (reason and date, never the reported text). The photos themselves are not in the file."""

from apps.accounts import services as accounts

from .models import Entry, EntryReport


@accounts.exporter("memories")
def export(user):
    entries = list(Entry.objects.filter(user=user).select_related("day", "org"))
    reports = list(EntryReport.objects.filter(reporter=user))
    if not (entries or reports):
        return None
    return {
        "entries": [
            {
                "written": row.created_at.isoformat(),
                "changed": row.updated_at.isoformat(),
                "text": row.body,
                "who_sees_it": row.audience,
                "day": row.day.title if row.day else None,
                "nonprofit": row.org.name if row.org else None,
                "photos": row.photos.count(),
            }
            for row in entries
        ],
        "reports_sent": [
            {"reason": row.reason, "sent": row.created_at.isoformat()} for row in reports
        ],
    }
