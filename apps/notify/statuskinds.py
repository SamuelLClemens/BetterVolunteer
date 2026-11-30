"""The notice kinds of the status reminders (S2): Active membership ending, and the fruit starting to fade. Encouraging, specific, one action, never shaming; email is the member's choice per kind, the notice in the app always stays."""

from datetime import date

from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy, ngettext

from apps.levels import ladder, status

from .kinds import Kind, Written, register

STATUS_ACTIVE = "status_active"  # stored on every notice of these kinds, so a slug never changes
STATUS_FRUIT = "status_fruit"
LOG_HOURS = ("hours:new", {})


def _day(iso):
    return date_format(date.fromisoformat(iso), "DATE_FORMAT")


def _fruit(number):
    level = ladder.get(number)
    return level.fruit_name if level else ""


def _hours_before(count, day, fruit):
    """The one action, in the founder's words: "8 hours before 1 March keeps your Mango"."""
    return ngettext(
        "%(count)s hour before %(day)s keeps your %(fruit)s.",
        "%(count)s hours before %(day)s keeps your %(fruit)s.",
        count,
    ) % {"count": count, "day": day, "fruit": fruit}


def status_active(facts):
    """`event` soon: Active ends on `date` and `need` hours keep it. ended: it ended today and the fruit is safe until `safe_until`."""
    fruit = _fruit(facts["level"])
    if facts["event"] == "soon":
        words = {"day": _day(facts["date"]), "count": facts["need"]}
        if facts["need"]:
            body = (
                ngettext(
                    "%(count)s more verified hour before %(day)s keeps you Active. Your hours and your fruit stay yours either way.",
                    "%(count)s more verified hours before %(day)s keep you Active. Your hours and your fruit stay yours either way.",
                    facts["need"],
                )
                % words
            )
        else:
            body = _("Your recent hours already keep you Active. Thank you.")
        return Written(_("Your Active membership runs until %(day)s") % words, body, LOG_HOURS)
    return Written(
        _("Your Active membership ended today"),
        _(
            "Your %(fruit)s is safe until %(day)s. Eight verified hours bring Active back and keep it. Your hours stay in your history."
        )
        % {"fruit": fruit, "day": _day(facts["safe_until"])},
        LOG_HOURS,
    )


def status_fruit(facts):
    """`event` fade: the fruit starts to fade on `date`; step: it drops a level on `date`. One action either way."""
    fruit = _fruit(facts["level"])
    day = _day(facts["date"])
    if facts["event"] == "fade":
        title = _("Your %(fruit)s is safe until %(day)s") % {"fruit": fruit, "day": day}
    else:
        title = _("Your %(fruit)s changes on %(day)s") % {"fruit": fruit, "day": day}
    body = _hours_before(status.config().active_minutes // 60, day, fruit)
    return Written(title, body + " " + _("Your hours stay in your history either way."), LOG_HOURS)


register(
    Kind(
        STATUS_ACTIVE,
        gettext_lazy("Your Active membership"),
        gettext_lazy("A month before Active ends, and on the day it ends."),
        status_active,
    )
)
register(
    Kind(
        STATUS_FRUIT,
        gettext_lazy("Your fruit level"),
        gettext_lazy(
            "Six months and one month before your fruit starts to fade, and before each step."
        ),
        status_fruit,
    )
)
