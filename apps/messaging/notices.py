"""The email notice of a new message (MS1): at most one notice a member each UTC day, made through apps/notify, which keeps to the day's email ceiling, the member's email choice and their language. Neither the notice nor its email names the sender or carries the message text."""

from django.utils import timezone

from apps.notify import kinds
from apps.notify import services as notify


def today():
    """The UTC day that keys the notice, so a member gets one a day at most."""
    return timezone.now().date().isoformat()


def tell_new_message(recipient):
    """Make the recipient's notice of a new message. A second message the same day makes no new notice (the key is unique), so no second email goes out."""
    notify.send(recipient.pk, kinds.MESSAGE_RECEIVED, key=today())
