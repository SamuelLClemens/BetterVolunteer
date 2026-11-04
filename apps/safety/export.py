"""Part of "Download my data" (E3a): the reports the member made (their own words only) and when our team hid or showed something of theirs, with the reason. Never who reported, never a staff note or a staff member."""

from django.db.models import Q

from apps.accounts import services as accounts

from . import config
from .models import HideLine, Report


@accounts.exporter("safety")
def export(user):
    return {
        "reports_made": [
            {
                "about": row.kind,
                "profile_handle": row.profile.handle if row.profile_id else None,
                "reason": row.reason,
                "reason_words": config.label(row.reason),
                "note": row.note,
                "sent": row.created_at.isoformat(),
            }
            for row in Report.objects.filter(reporter=user).select_related("profile")
        ],
        "hidden_or_shown": [
            {
                "about": row.kind,
                "image_use": row.image.kind if row.image_id else None,
                "now": "hidden" if row.to_hidden else "shown",
                "reason": row.reason,
                "reason_words": config.label(row.reason),
                "when": row.at.isoformat(),
            }
            for row in HideLine.objects.filter(Q(profile__user=user) | Q(image__owner=user))
            .select_related("image")
            .order_by("id")
        ],
    }
