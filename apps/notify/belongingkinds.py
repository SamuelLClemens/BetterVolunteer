"""The notice kind of slice SO2: the recap of a day is ready. In-app only (no email is sent). The words name nobody but the day."""

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from .kinds import RECAP_READY, Kind, Written, register


def recap_ready(facts):
    return Written(
        _("Your recap is ready"),
        _("You checked out of %(title)s. See what the day came to.") % {"title": facts["title"]},
        ("belonging:recap", {"event": facts["event"]}),
    )


register(
    Kind(
        RECAP_READY,
        gettext_lazy("Your recap of a day"),
        gettext_lazy("When you check out of a volunteer day and its recap is ready."),
        recap_ready,
        email=False,
    )
)
