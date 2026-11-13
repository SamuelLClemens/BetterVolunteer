"""The notice kinds of slice OP1: a place on a role was confirmed or declined, and a new role asks for a skill the member declared. Both lead to the day's page."""

from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.events import skills

from .kinds import ROLE_SKILL, ROLE_UPDATE, Kind, Written, register


def role_update(facts):
    if facts["status"] == "confirmed":
        title = _("You are confirmed as %(role)s for %(title)s") % facts
        body = (
            _(
                "%(org)s has a place for you. Open the day to see where and when, or to leave it if your plans changed."
            )
            % facts
        )
    else:
        title = _("%(org)s could not take you as %(role)s this time") % facts
        body = _("Other days and roles are open. You can look for another one.")
    return Written(title, body, ("events:detail", {"pk": facts["event"]}))


def role_skill(facts):
    names = ", ".join(str(skills.label(key)) for key in facts["skills"])
    return Written(
        _("%(role)s needs your skills") % facts,
        _("%(org)s asks for: %(skills)s. Open the day to read about the role and join it.")
        % {**facts, "skills": names},
        ("events:detail", {"pk": facts["event"]}),
    )


register(
    Kind(
        ROLE_UPDATE,
        gettext_lazy("An answer about a role you asked for"),
        gettext_lazy(
            "When a nonprofit confirms or declines you, or a place opens on a waiting list."
        ),
        role_update,
    )
)
register(
    Kind(
        ROLE_SKILL,
        gettext_lazy("A role that needs your skills"),
        gettext_lazy(
            "When a nonprofit near you adds a role asking for a skill you declared. At most two a day, and only if you turned skill alerts on in your profile."
        ),
        role_skill,
    )
)
