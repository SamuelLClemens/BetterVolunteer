"""The notice kind of connections (PV1b): someone asked to connect. The notice and its email name nobody (the request page shows the asker's name); connections keys it by the UTC day, so a member gets at most one a day."""

from django.utils.translation import gettext, gettext_lazy

from .kinds import CONNECTION_ASKED, Kind, Written, register


def _write(facts):
    return Written(
        title=gettext("Someone asked to connect"),
        body=gettext("A member asked to connect with you on Better Volunteer. Sign in to answer."),
        link=("audience:connections", {}),
    )


register(
    Kind(
        slug=CONNECTION_ASKED,
        label=gettext_lazy("Connection requests"),
        about=gettext_lazy("When someone asks to connect with you: at most one email a day."),
        write=_write,
    )
)
