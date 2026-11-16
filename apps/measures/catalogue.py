"""The measures of section 13 of docs/MASTER-PLAN.md and the pilot measures of docs/VISION.md section 14, in the order the page shows them: the words of each label and basis, its kind, and the DRAFT target it is printed beside (the number itself is read from data/measures.json). A measure without stored data has kind "absent" and says why."""

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

GROUPS = (
    ("north", _("North star")),
    ("supply", _("Supply")),
    ("find", _("Find and show-up")),
    ("belong", _("Belonging and nonprofits")),
    ("business", _("Businesses")),
    ("pilot", _("Success measures per city (docs/VISION.md section 14)")),
)


@dataclass(frozen=True)
class Measure:
    key: str  # the key figures.py fills
    group: str
    label: object
    basis: object  # how it is counted, or why it is not measured; {days} is the metro window
    kind: str  # "hours", "count", "share", "median" or "absent"
    target: object = None  # the DRAFT target's text with {value}; None when section 13 gives none
    target_key: str = ""  # the number's key in data/measures.json
    percent: bool = False  # the number is a percentage


MEASURES = (
    Measure(
        "north_star",
        "north",
        _("Verified volunteer hours, last full month"),
        _(
            "Verified hours a team confirmed, by the place of the day (its city, else its nonprofit's city). Only verified hours count."
        ),
        "hours",
    ),
    Measure(
        "opportunities",
        "supply",
        _("Upcoming opportunities, next {days} days"),
        _(
            "Days and ongoing roles of approved nonprofits that start within {days} days, by the place of the day. Remote days are in no metro."
        ),
        "count",
    ),
    Measure(
        "posting",
        "supply",
        _("Nonprofits posting"),
        _("Approved nonprofits with an opportunity within the same {days} days."),
        "count",
    ),
    Measure(
        "time_to_post",
        "supply",
        _("Median time to post"),
        _(
            "Not stored: the moment a posting was started is not kept, only the moment it was saved."
        ),
        "absent",
        target=_("DRAFT target: under {value} minutes"),
        target_key="time_to_post_minutes",
    ),
    Measure(
        "find_sign_up",
        "find",
        _("Searches that end in a sign-up"),
        _("Not stored: Find keeps no record of a search, by design."),
        "absent",
    ),
    Measure(
        "show_up",
        "find",
        _("Show-up rate"),
        _(
            "Sign-ups for days that ended in the last 90 days, and the share of them with verified hours on that day."
        ),
        "share",
        target=_("DRAFT target: {value}"),
        target_key="show_up",
        percent=True,
    ),
    Measure(
        "second_day",
        "find",
        _("Second verified day within 60 days"),
        _(
            "First-timers whose first verified day fell 60 to 150 days ago, and the share with a second verified day within 60 days of it."
        ),
        "share",
        target=_("DRAFT target: {value} of first-timers"),
        target_key="second_day",
        percent=True,
    ),
    Measure(
        "belonging",
        "belong",
        _("Verified days done with a connection or crew member"),
        _(
            "Not stored: no record says who came to a day together, and crews (SO1) are still to come."
        ),
        "absent",
        target=_("DRAFT target: {value}"),
        target_key="belonging",
        percent=True,
    ),
    Measure(
        "spots",
        "belong",
        _("Share of spots filled"),
        _(
            "Sign-ups over spots, for days that ended in the last 90 days and have a set number of spots: the day's limit, or the limits of all its roles."
        ),
        "share",
        target=_("DRAFT target: {value}"),
        target_key="spots",
        percent=True,
    ),
    Measure(
        "redemptions",
        "business",
        _("Redemptions, last full month"),
        _("Cards scanned at the metro's pledged businesses in the last full calendar month."),
        "count",
    ),
    Measure(
        "repeat",
        "business",
        _("Repeat-redemption rate"),
        _(
            "Members who scanned at a pledged business in the last 90 days, and the share of them who scanned more than once."
        ),
        "share",
    ),
    Measure(
        "pilot_nonprofits",
        "pilot",
        _("Claimed nonprofits"),
        _("Approved nonprofits now."),
        "count",
        target=_("DRAFT target: {value}"),
        target_key="pilot_nonprofits",
    ),
    Measure(
        "pilot_businesses",
        "pilot",
        _("Pledged businesses"),
        _("Businesses with a pledge that has not ended, now."),
        "count",
        target=_("DRAFT target: {value}"),
        target_key="pilot_businesses",
    ),
    Measure(
        "pilot_members",
        "pilot",
        _("Active members"),
        _("Members who gave this city and have eight verified hours in the last 365 days, now."),
        "count",
        target=_("DRAFT target: {value}"),
        target_key="pilot_members",
    ),
    Measure(
        "pilot_auto",
        "pilot",
        _("Hours verified automatically"),
        _(
            "Verified entries of the last 90 days that a check-in rule verified, as a share of all verified entries of that period."
        ),
        "share",
        target=_("DRAFT target: at least {value}"),
        target_key="pilot_auto",
        percent=True,
    ),
    Measure(
        "pilot_verify",
        "pilot",
        _("Median verification time"),
        _(
            "Verified entries of the last 90 days, from submission to decision. The median is shown only as under or not under the target."
        ),
        "median",
        target=_("DRAFT target: under {value} hours"),
        target_key="pilot_verify_hours",
    ),
    Measure(
        "pilot_benefit",
        "pilot",
        _("Active members who claim or donate a benefit each month"),
        _("Not stored: a benefit choice keeps only its last change, not a monthly history."),
        "absent",
        target=_("DRAFT target: {value}"),
        target_key="pilot_benefit",
        percent=True,
    ),
    Measure(
        "pilot_fraud",
        "pilot",
        _("Fraud flags, share of hours"),
        _(
            "Entries of the last 90 days that a check-in rule flagged for review, as a share of all entries of that period."
        ),
        "share",
        target=_("DRAFT target: under {value}"),
        target_key="pilot_fraud",
        percent=True,
    ),
    Measure(
        "pilot_interviews",
        "pilot",
        _("P1 and P2 members interviewed"),
        _("Not stored: interviews are not kept in the app."),
        "absent",
        target=_("DRAFT target: at least {value} of each"),
        target_key="pilot_interviews",
    ),
)
