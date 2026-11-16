"""The notice kind of messaging (MS1): a member has a new message. The notice and its email name no sender and carry no message text; messaging keys it by the UTC day, so a member gets at most one a day."""

from django.utils.translation import gettext, gettext_lazy

from .kinds import MESSAGE_RECEIVED, Kind, Written, register


def _write(facts):
    return Written(
        title=gettext("New message"),
        body=gettext("Someone wrote to you on Better Volunteer. Sign in to read the message."),
        link=("messaging:inbox", {}),
    )


register(
    Kind(
        slug=MESSAGE_RECEIVED,
        label=gettext_lazy("New messages"),
        about=gettext_lazy("When someone writes to you: at most one email a day."),
        write=_write,
    )
)
