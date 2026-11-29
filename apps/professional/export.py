"""Part of "Download my data" (G11): the audience of each professional part and the member's record links (their parts, label, dates and state; never the address, which is not stored)."""

from apps.accounts import services as accounts

from .models import PartAudience, RecordLink


@accounts.exporter("professional")
def export(user):
    """The member's professional parts with their audiences and their record links, or None when there is nothing."""
    rows = PartAudience.objects.filter(user=user).prefetch_related("lists").order_by("key")
    links = RecordLink.objects.filter(user=user).order_by("id")
    if not rows and not links:
        return None
    return {
        "parts": {
            row.key: {"audience": row.audience, "lists": sorted(n.name for n in row.lists.all())}
            for row in rows
        },
        "record_links": [
            {
                "note": link.note,
                "parts": link.parts,
                "shows_name": link.show_name,
                "made": link.created_at.isoformat(),
                "expires": link.expires_at.isoformat(),
                "revoked": link.revoked_at.isoformat() if link.revoked_at else None,
            }
            for link in links
        ],
    }
