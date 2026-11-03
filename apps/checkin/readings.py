"""Position readings during a stay (H4): each reading is compared with the venue and dropped; a check-in keeps how many were inside, outside or unusable and the time of the last one inside."""

from datetime import timedelta

from .policy import policy


def counts(inside, now):
    """The fields a check-in starts with after its first reading."""
    return {**_kind(inside), "last_inside_at": now if inside else None}


def _kind(inside):
    return {
        "readings_inside": int(inside is True),
        "readings_outside": int(inside is False),
        "readings_none": int(inside is None),
    }


def tally(checkin, inside, now):
    """Add one reading to the check-in (not saved): the counts, and the time when it was inside."""
    if inside:
        checkin.readings_inside += 1
        checkin.last_inside_at = max(now, checkin.last_inside_at or now)
    elif inside is False:
        checkin.readings_outside += 1
    else:
        checkin.readings_none += 1


def total(checkin):
    return checkin.readings_inside + checkin.readings_outside + checkin.readings_none


def too_many(checkin, now):
    """Readings come every `every` minutes at most; a stream faster than twice that is ignored, so the counts and the last time inside cannot be pumped up."""
    allowed = (now - checkin.checked_in_at) // (policy().every / 2) + 2
    return total(checkin) >= allowed


def due_in(checkin, now):
    """Seconds until the open page should read again: a full interval after the last reading inside, or now when there has been none lately."""
    last = checkin.last_inside_at or checkin.checked_in_at
    return max(0, int((last + policy().every - now) // timedelta(seconds=1)))
