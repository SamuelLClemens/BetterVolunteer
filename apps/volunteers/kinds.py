"""The notice kinds of slice NP2: a place opened for someone on a waiting list, and the confirmation two days before a day that asks whether the person still comes."""

from datetime import date

from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.notify.kinds import Kind, Written, register

from . import tokens

SPOT_OPENED = "spot_opened"  # stored on every notice of the kind, so the slug never changes
DAY_CONFIRM = "day_confirm"


def _words(facts):
    """The day and start time on the venue's clock, as written when the notice was made."""
    day = date_format(date.fromisoformat(facts["day"]), "DATE_FORMAT")
    return {"day": day, "time": facts["time"], "title": facts["title"], "org": facts["org"]}


def spot_opened(facts):
    words = _words(facts)
    return Written(
        _("A place opened: you are in for %(title)s") % words,
        _(
            "%(org)s had a place free, so you moved up from the waiting list. The day is on %(day)s at %(time)s. If you cannot come, leave the day so the next person can have the place."
        )
        % words,
        ("events:detail", {"pk": facts["event"]}),
    )


def day_confirm(facts):
    words = _words(facts)
    link = {"pk": facts["event"], "token": tokens.make(facts["user"], facts["event"])}
    return Written(
        _("Coming up on %(day)s: %(title)s. Still coming?") % words,
        _(
            "%(org)s is expecting you at %(time)s. If you can still come, you need do nothing. If you cannot, open this notice and tap I cannot come, so your place can go to someone else."
        )
        % words,
        ("volunteers:cannot", link),
    )


register(
    Kind(
        SPOT_OPENED,
        gettext_lazy("A place opened for you"),
        gettext_lazy(
            "When you wait for a full day and a place frees up: you are signed up at once."
        ),
        spot_opened,
    )
)
register(
    Kind(
        DAY_CONFIRM,
        gettext_lazy("Still coming? Two days before"),
        gettext_lazy(
            "Two days before a volunteer day you joined, with one tap to say you cannot come."
        ),
        day_confirm,
    )
)
