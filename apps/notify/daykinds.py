"""The notice kinds of slice L8b: a message from a nonprofit's team to the people signed up for a day, and the reminder the day before. Both lead to the day's page."""

from datetime import date

from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, ngettext

from .kinds import DAY_MESSAGE, DAY_REMINDER, DAYS_OPEN, Kind, Written, register


def _when(facts):
    """The day and start time on the venue's clock, as written when the notice was made."""
    day = date_format(date.fromisoformat(facts["day"]), "DATE_FORMAT")
    return {"day": day, "time": facts["time"], "title": facts["title"], "org": facts["org"]}


def day_message(facts):
    words = _when(facts)
    return Written(
        _("%(org)s wrote about %(title)s") % words,
        _("%(message)s (The day is on %(day)s at %(time)s.)")
        % {**words, "message": facts["message"]},
        ("events:detail", {"pk": facts["event"]}),
    )


def day_reminder(facts):
    words = _when(facts)
    return Written(
        _("Tomorrow: %(title)s") % words,
        _(
            "%(org)s is expecting you on %(day)s at %(time)s. Open the day to see where, or to leave it if your plans changed."
        )
        % words,
        ("events:detail", {"pk": facts["event"]}),
    )


def days_open(facts):
    """L9: the first time volunteer days are open where a member lives (their city, else their country)."""
    words = {"place": facts["place"], "count": facts["count"]}
    return Written(
        _("Volunteer days are open near you"),
        ngettext(
            "%(count)s volunteer day is open in %(place)s. Pick one and check in when you arrive.",
            "%(count)s volunteer days are open in %(place)s. Pick one and check in when you arrive.",
            facts["count"],
        )
        % words,
        ("events:list", {}),
    )


register(
    Kind(
        DAY_MESSAGE,
        gettext_lazy("A message about a day you joined"),
        gettext_lazy("When a nonprofit's team writes to the people signed up for a volunteer day."),
        day_message,
    )
)
register(
    Kind(
        DAY_REMINDER,
        gettext_lazy("Reminder the day before"),
        gettext_lazy("The day before a volunteer day you joined."),
        day_reminder,
    )
)
register(
    Kind(
        DAYS_OPEN,
        gettext_lazy("Days open near you"),
        gettext_lazy("Once, when volunteer days first open in your city or country."),
        days_open,
    )
)
