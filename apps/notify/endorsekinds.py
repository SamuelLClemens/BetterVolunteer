"""The notice kind of slice NP1: a nonprofit offered the member an endorsement. It leads to Feedback, where the member accepts or hides it. In-app only (no email is sent)."""

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from .kinds import ENDORSEMENT_OFFERED, Kind, Written, register


def endorsement_offered(facts):
    return Written(
        _("%(org)s offered you an endorsement") % facts,
        _(
            "Read it, then accept it to show it on your public profile, or hide it. Nothing is shown unless you accept."
        ),
        ("ratings:mine", {}),
    )


register(
    Kind(
        ENDORSEMENT_OFFERED,
        gettext_lazy("An endorsement offered to you"),
        gettext_lazy("When a nonprofit you volunteered with offers or changes an endorsement."),
        endorsement_offered,
        email=False,
    )
)
