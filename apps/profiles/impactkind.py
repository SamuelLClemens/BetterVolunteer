"""The notice kind of the monthly impact email (IM1): last month's verified time, progress to the next fruit, the profile views and benefit reach where they are counted, and one suggested day. In December it is the Year in volunteering instead, the same one email. A member's choice on /settings/notices/ turns the email off (and then no digest is made at all)."""

from datetime import date

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.core.datewords import wdate_sentence
from apps.hours.services import format_duration
from apps.notify.kinds import Kind, Written, register

IMPACT_DIGEST = "impact_digest"  # stored on every notice of this kind, so it never changes


def impact_digest(facts):
    """Words from the stored facts only: a month, lengths of time, a fruit, counts and a day's title."""
    parts = []
    if facts.get("year"):
        title = _("Your year in volunteering %(year)s") % {"year": facts["year"]}
        link = ("profiles:year_of", {"year": facts["year"]})
        parts.append(
            _("%(time)s verified in the year.") % {"time": format_duration(facts["minutes_year"])}
        )
    else:
        year, month = (int(part) for part in facts["month"].split("-"))
        name = wdate_sentence(date(year, month, 1), "F Y")
        title = _("Your impact in %(month)s: %(time)s verified") % {
            "month": name,
            "time": format_duration(facts["minutes_month"]),
        }
        link = ("profiles:impact", {})
    if facts.get("next_fruit"):
        parts.append(
            _("%(hours)s h to %(fruit)s.")
            % {"hours": facts["hours_to_next"], "fruit": facts["next_fruit"]}
        )
    if facts.get("views") is not None:
        parts.append(
            _("Your profile was viewed %(count)s times in that month (a count only).")
            % {"count": facts["views"]}
        )
    if facts.get("reached"):
        parts.append(
            _("Your donated benefits reached %(count)s members.") % {"count": facts["reached"]}
        )
    if facts.get("day_title"):
        parts.append(_("A day for you: %(title)s.") % {"title": facts["day_title"]})
    return Written(title, " ".join(parts), link)


register(
    Kind(
        IMPACT_DIGEST,
        gettext_lazy("Your monthly impact"),
        gettext_lazy(
            "At most one email a month with your verified hours, how close you are to the next fruit and one day that suits you; in December it is your Year in volunteering. Turn it off here and none is made."
        ),
        impact_digest,
    )
)
