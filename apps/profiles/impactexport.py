"""Part of "Download my data" (IM1): the daily view totals kept for the member's items. Totals only: there is no viewer in them to export."""

from apps.accounts import services as accounts

from .models import ViewDay


@accounts.exporter("view_totals")
def export(user):
    rows = ViewDay.objects.filter(owner=user).order_by("day", "kind", "item")
    if not rows.exists():
        return None
    return [
        {"kind": row.kind, "item": row.item, "day": row.day.isoformat(), "count": row.count}
        for row in rows
    ]
