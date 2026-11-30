"""Part of "Download my data" (slice ID1): each identity outcome kept for the member (never an image or a document number, none is stored)."""

from apps.accounts import services as accounts

from .models import IdentityCheck


@accounts.exporter("identity")
def export(user):
    rows = IdentityCheck.objects.filter(user=user).exclude(state="pending")
    if not rows.exists():
        return None
    return [
        {
            "method": row.method,
            "outcome": row.state,
            "over_18": row.over_18,
            "date": row.checked_on.isoformat() if row.checked_on else None,
            "provider": row.provider or None,
            "reference": row.reference or None,
            "reason_asked": row.moment or None,
            "document_type": row.document_type or None,
            "checked_by_nonprofit": row.org.name if row.org_id else None,
        }
        for row in rows
    ]
