"""The notice kinds of slice E4: hours decided (H1 to H3's decision), a correction decided (H3) and noted hours sent when a nonprofit's claim is approved (H1)."""

from datetime import date

from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.hours.services import format_duration

from .kinds import CORRECTION_DECIDED, HOURS_DECIDED, NOTES_SENT, Kind, Written, register


def _day(facts):
    return date_format(date.fromisoformat(facts["worked_on"]), "DATE_FORMAT")


def _entry(facts):
    """The entry's own page: a member's own hours, the only place its decision and the team's reason are shown."""
    return ("hours:detail", {"pk": facts["entry"]})


def hours_decided(facts):
    words = {"org": facts["org"], "length": format_duration(facts["minutes"]), "day": _day(facts)}
    if facts["verdict"] == "verified":
        return Written(
            _("Your hours at %(org)s were verified") % words,
            _("%(length)s on %(day)s now count toward your verified hours.") % words,
            _entry(facts),
        )
    return Written(
        _("Your hours at %(org)s were declined") % words,
        _("%(length)s on %(day)s were not verified. Open them to see why and what you can do.")
        % words,
        _entry(facts),
    )


def correction_decided(facts):
    words = {"org": facts["org"], "length": format_duration(facts["minutes"]), "day": _day(facts)}
    if facts["verdict"] == "verified":
        return Written(
            _("Your correction at %(org)s was verified") % words,
            _("The corrected hours, %(length)s on %(day)s, now replace the entry they corrected.")
            % words,
            _entry(facts),
        )
    return Written(
        _("Your correction at %(org)s was declined") % words,
        _("The hours you asked to correct stay as they were. Open the correction to see why.")
        % words,
        _entry(facts),
    )


def notes_sent(facts):
    words = {
        "org": facts["org"],
        "count": facts["count"],
        "length": format_duration(facts["minutes"]),
    }
    return Written(
        _("Your noted hours went to %(org)s") % words,
        _(
            "%(org)s has joined Better Volunteer, so the hours you noted there went to its team to verify. Notes sent: %(count)s. Time in all: %(length)s."
        )
        % words,
        ("hours:mine", {}),
    )


register(
    Kind(
        HOURS_DECIDED,
        gettext_lazy("Hours verified or declined"),
        gettext_lazy("When a nonprofit's team decides hours you logged."),
        hours_decided,
    )
)
register(
    Kind(
        CORRECTION_DECIDED,
        gettext_lazy("Correction decided"),
        gettext_lazy("When a nonprofit's team decides a correction you asked for."),
        correction_decided,
    )
)
register(
    Kind(
        NOTES_SENT,
        gettext_lazy("Noted hours sent"),
        gettext_lazy("When a nonprofit joins and the hours you noted there go to its team."),
        notes_sent,
    )
)
