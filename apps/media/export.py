"""Part of "Download my data" (E1): what we hold about each image the person stored, never the bytes and never the key."""

from apps.accounts import services as accounts

from .models import Image


@accounts.exporter("images")
def export(user):
    return [
        {
            "kind": row.kind,
            "size_bytes": row.size,
            "created": row.created.isoformat(),
            "removed": row.removed.isoformat() if row.removed else None,
        }
        for row in Image.objects.filter(owner=user)
    ]
