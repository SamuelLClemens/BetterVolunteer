"""What the hours rules tell a member (E4): a notice when a team decides their hours or a correction, and when noted hours are sent after a claim is approved. Only a public name, a length, a date and an entry number are handed over."""

from apps.notify import services as notify
from apps.notify.kinds import CORRECTION_DECIDED, HOURS_DECIDED, NOTES_SENT


def decided(entry):
    """`entry` was just verified or declined by a person. The reason a team gave is never copied: the member reads it on the entry's own page."""
    kind = CORRECTION_DECIDED if entry.corrects_id else HOURS_DECIDED
    notify.send(
        entry.user_id,
        kind,
        key=f"entry:{entry.pk}",
        entry=entry.pk,
        org=entry.org.name,
        minutes=entry.minutes,
        worked_on=entry.worked_on.isoformat(),
        verdict=entry.status,
    )


def notes_sent(org, per_member):
    """A claim was approved and notes went to its team: one notice for each member, `per_member` being {user id: (notes, minutes)}."""
    for user_id, (count, minutes) in per_member.items():
        notify.send(
            user_id, NOTES_SENT, key=f"claim:{org.pk}", org=org.name, count=count, minutes=minutes
        )
