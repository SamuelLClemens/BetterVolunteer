"""The notice kind of slice SO3: a crew member asked you to a social after a day. In-app only (no email is sent). The words name the crew, the business and the day, never a person."""

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from .kinds import SOCIAL_INVITE, Kind, Written, register


def social_invite(facts):
    return Written(
        _("Your crew is asked to a social"),
        _(
            "%(business)s hosts a social after %(title)s. %(crew)s is asked: open the day to see when and where, and to answer."
        )
        % {"business": facts["business"], "title": facts["title"], "crew": facts["crew"]},
        ("events:detail", {"pk": facts["event"]}),
    )


register(
    Kind(
        SOCIAL_INVITE,
        gettext_lazy("A social your crew is asked to"),
        gettext_lazy(
            "When someone in a crew you are in asks the crew to a social after a day you were on."
        ),
        social_invite,
        email=False,
    )
)
