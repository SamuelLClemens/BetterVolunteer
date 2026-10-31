"""Part of "Download my data": every hours entry with what happened to it, the notes of its trail (old and new values of an edit, H3) and the entry a correction replaces."""

from apps.accounts import services as accounts

from .models import HourEntry


@accounts.exporter("hours")
def rows(user):
    return [
        {
            "id": entry.pk,
            "corrects": entry.corrects_id,
            "organization": entry.org.name,
            "date": entry.worked_on.isoformat(),
            "minutes": entry.minutes,
            "description": entry.description,
            "status": entry.status,
            "noted_on": entry.noted_on.isoformat() if entry.noted_on else None,
            "starts_at": entry.starts_at.isoformat() if entry.starts_at else None,
            "ends_at": entry.ends_at.isoformat() if entry.ends_at else None,
            "tz": entry.tz,
            "decided_at": entry.decided_at.isoformat() if entry.decided_at else None,
            "decision_note": entry.decision_note,
            "trail": [
                {"action": step.action, "at": step.created_at.isoformat(), "note": step.note}
                for step in entry.trail.all()
            ],
        }
        for entry in HourEntry.objects.filter(user=user)
        .select_related("org")
        .prefetch_related("trail")
    ]
