"""Risk flags for check-ins: each rule compares one check-in with the person's earlier ones (venues and times, never a stored position)."""

from datetime import timedelta

from apps.events import geo

from .models import CheckIn

MAX_SPEED_KMH = (
    200  # faster than anyone drives between two venues; a flight is not a volunteer commute
)
MIN_TRAVEL_M = 1000  # venues closer than this cannot show an impossible speed
LOOKBACK = timedelta(hours=24)  # earlier check-ins this recent are compared
REPEAT_LIMIT = 2  # earlier readings identical to this one before it counts as copied


def impossible_speed(user, event, when):
    """True when the person's earlier check-in was at a venue too far away to have reached this one in time.

    The time is measured from when they were last seen there (check-out, or check-in while still open);
    a negative gap means being at two far-apart venues at once."""
    earlier = (
        CheckIn.objects.filter(user=user, checked_in_at__gte=when - LOOKBACK)
        .exclude(event=event)
        .select_related("event")
    )
    for other in earlier:
        metres = geo.distance_m(
            other.event.latitude, other.event.longitude, event.latitude, event.longitude
        )
        if metres < MIN_TRAVEL_M:
            continue
        hours = ((when - (other.checked_out_at or other.checked_in_at)).total_seconds()) / 3600
        if hours <= 0 or metres / 1000 / hours > MAX_SPEED_KMH:
            return True
    return False


def repeated_reading(user, event, distance, accuracy):
    """True when this reading (distance from the pin and accuracy, to the metre) matches `REPEAT_LIMIT` earlier ones
    at the same venue: real phones drift, a faked position does not."""
    if distance is None or accuracy is None:
        return False
    same_venue = CheckIn.objects.filter(
        user=user, event__latitude=event.latitude, event__longitude=event.longitude
    )
    matches = (
        same_venue.filter(in_distance_m=distance, in_accuracy_m=accuracy).count()
        + same_venue.filter(out_distance_m=distance, out_accuracy_m=accuracy).count()
    )
    return matches >= REPEAT_LIMIT


def out_of_order(checked_in_at, when):
    """True when the check-out is stamped no later than the check-in (a wrong clock or a replayed request)."""
    return when <= checked_in_at
