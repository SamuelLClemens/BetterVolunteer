"""A member's own sign-ups and requests with their times in "Download my data" (slice N1)."""

from apps.accounts import services as accounts

from .models import Intake


@accounts.exporter("response_times")
def response_times(user):
    return [
        {
            "organization": row.org.name,
            "title": row.event.title,
            "kind": row.kind,
            "asked_at": row.created_at.isoformat(),
            "answer": row.response,
            "answered_at": row.responded_at.isoformat() if row.responded_at else None,
        }
        for row in Intake.objects.filter(user=user).select_related("org", "event")
    ]
