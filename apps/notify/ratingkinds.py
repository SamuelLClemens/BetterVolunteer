"""The notice kinds of slice RT1: a nonprofit recorded or changed a rating or red flag about the member, and staff decided the member's request for a review. In-app only (no email is sent). The words name no nonprofit and no reason: the member opens Feedback to read the record."""

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from .kinds import APPEAL_DECIDED, RECORD_ABOUT_YOU, Kind, Written, register


def record_about_you(facts):
    return Written(
        _("A nonprofit recorded something about you"),
        _(
            "Open it to read it and answer it, or to ask Better Volunteer staff to review it. Nobody else can see it."
        ),
        ("ratings:about_me", {}),
    )


def appeal_decided(facts):
    return Written(
        _("Staff decided your request for a review"),
        _("Open it to read what they decided and why."),
        ("ratings:about_me", {}),
    )


register(
    Kind(
        RECORD_ABOUT_YOU,
        gettext_lazy("A record about you"),
        gettext_lazy("When a nonprofit records or changes a rating or red flag about you."),
        record_about_you,
        email=False,
    )
)
register(
    Kind(
        APPEAL_DECIDED,
        gettext_lazy("A decision on your request for a review"),
        gettext_lazy("When staff decide your request to review a record."),
        appeal_decided,
        email=False,
    )
)
