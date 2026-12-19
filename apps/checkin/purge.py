"""Location retention (BV2-7): clear the stored location results of a settled check-in once the retention period of data/checkin.json has passed. The check-in itself, its outcome, flags and methods stay; only the inside or outside result, the distance, the accuracy and the reading counts go."""

from datetime import timedelta

from django.utils import timezone

from .models import CheckIn
from .policy import policy

CLEARED = {
    "in_inside": None,
    "in_distance_m": None,
    "in_accuracy_m": None,
    "out_inside": None,
    "out_distance_m": None,
    "out_accuracy_m": None,
    "readings_inside": 0,
    "readings_outside": 0,
    "readings_none": 0,
    "last_inside_at": None,
}


def due(now=None, keep=None):
    """Check-ins that ended before the retention period and whose hours are settled (open ones and ones waiting for the team are never touched), and that still hold a result."""
    now = now or timezone.now()
    keep = keep if keep is not None else policy().retention
    held = (
        CheckIn.objects.filter(checked_out_at__lt=now - keep)
        .exclude(outcome__in=("open", "review"))
        .exclude(
            in_inside__isnull=True,
            in_distance_m__isnull=True,
            in_accuracy_m__isnull=True,
            out_inside__isnull=True,
            out_distance_m__isnull=True,
            out_accuracy_m__isnull=True,
            readings_inside=0,
            readings_outside=0,
            readings_none=0,
            last_inside_at__isnull=True,
        )
    )
    return held


def purge(now=None, keep=None):
    """Clear the location results of every check-in that is due. Returns how many check-ins were cleared. Safe to run more than once a day."""
    if (keep if keep is not None else policy().retention) <= timedelta(0):
        return 0
    return due(now, keep).update(**CLEARED)
