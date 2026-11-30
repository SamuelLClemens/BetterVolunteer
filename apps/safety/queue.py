"""One count of everything waiting for staff (E3b): open reports of every kind that has them, and the members whose posting is limited. Counts only; each kind is read and settled in its own admin page."""

from apps.memories.models import EntryReport
from apps.messaging.models import MessageReport
from apps.ratings.models import ReviewReport

from . import restrictions
from .models import Report


def open_counts():
    """Name -> number of open reports (or limited members), in the order staff read them."""
    return {
        "profile and image reports": Report.objects.filter(resolution__isnull=True).count(),
        "journal entry reports": EntryReport.objects.filter(settled_at__isnull=True).count(),
        "message reports": MessageReport.objects.filter(settled_at__isnull=True).count(),
        "review reports (no settle step; all shown)": ReviewReport.objects.count(),
        "members with a posting limit": restrictions.limited_ids().count(),
    }
