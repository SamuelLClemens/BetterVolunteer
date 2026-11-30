"""Part of "Download my data" (slice C14): each waiver version the member accepted, with the name and date they typed and the text they accepted."""

from apps.accounts import services as accounts

from .models import Acceptance


@accounts.exporter("waivers")
def export(user):
    rows = Acceptance.objects.filter(user=user).select_related("waiver__org")
    if not rows.exists():
        return None
    return [
        {
            "nonprofit": row.waiver.org.name,
            "version": row.waiver.number,
            "title": row.waiver.title,
            "text": row.waiver.body,
            "typed_name": row.full_name,
            "typed_date": row.typed_date.isoformat(),
            "accepted_at": row.accepted_at.isoformat(),
        }
        for row in rows
    ]
