"""A colleague's place on a business's volunteering team and their consent (slice BZ2; items 90 and 174). Joining is opt-in by a link sent to a work address, which is never kept. Counting hours is a second, separate choice that can be withdrawn at any time: withdrawing hides every hour from the figures at once, and starting again counts only the hours worked from that day, so what was worked while it was off never counts."""

from django.utils import timezone

from .models import Employee


def place_of(user):
    """The member's place on a team, or None (and for a visitor)."""
    if not user.is_authenticated:
        return None
    return Employee.objects.filter(member=user).select_related("business").first()


def set_counting(place, on, today=None):
    """Tick or untick "Count my verified hours". Ticking again while it is on keeps the original day."""
    if on and place.counting_since is None:
        place.counting_since = today or timezone.localdate()
        place.save(update_fields=["counting_since"])
    elif not on and place.counting_since is not None:
        place.counting_since = None
        place.save(update_fields=["counting_since"])


def leave(user):
    """Leave the team: the place is deleted, and with it the consent."""
    Employee.objects.filter(member=user).delete()
