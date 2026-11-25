"""The notice kinds of slice SO1: a crew signed the member up for a day (a place is held for them), a held place lapsed, and a friend took the place a member held. In-app only (no email is sent). The words name no crew member but the friend who took a place."""

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from .kinds import BUDDY_JOINED, CREW_DAY_HELD, HOLD_LAPSED, Kind, Written, register


def _day_link(facts):
    return ("events:detail", {"pk": facts["event"]})


def crew_day_held(facts):
    return Written(
        _("Your crew signed up for a day"),
        _(
            "%(crew)s signed up for %(title)s. A place is held for you for up to %(hours)s hours: open the day to take it. If you do nothing, the place goes back to everyone else."
        )
        % {"crew": facts["crew"], "title": facts["title"], "hours": facts["hours"]},
        _day_link(facts),
    )


def hold_lapsed(facts):
    if facts.get("source") == "buddy":
        body = _(
            "The place you held for a friend on %(title)s was not taken in time and is free again."
        )
    else:
        body = _("The place held for you on %(title)s was not taken in time and is free again.")
    return Written(_("A held place lapsed"), body % {"title": facts["title"]}, _day_link(facts))


def buddy_joined(facts):
    return Written(
        _("Your friend took the place"),
        _("%(name)s took the place you held on %(title)s.")
        % {"name": facts["name"], "title": facts["title"]},
        _day_link(facts),
    )


register(
    Kind(
        CREW_DAY_HELD,
        gettext_lazy("A place held by your crew"),
        gettext_lazy("When a crew you are in signs up for a day and holds a place for you."),
        crew_day_held,
        email=False,
    )
)
register(
    Kind(
        HOLD_LAPSED,
        gettext_lazy("A held place lapsed"),
        gettext_lazy(
            "When a place held for you, or one you held for a friend, was not taken in time."
        ),
        hold_lapsed,
        email=False,
    )
)
register(
    Kind(
        BUDDY_JOINED,
        gettext_lazy("Your friend took the place"),
        gettext_lazy("When a friend takes the place you held for them."),
        buddy_joined,
        email=False,
    )
)
