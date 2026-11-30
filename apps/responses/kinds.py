"""The notice kind of slice N1: a nonprofit's team is told that sign-ups or role requests have waited for an answer."""

from django.utils.translation import gettext_lazy, ngettext

from apps.notify.kinds import Kind, Written, register

RESPONSE_NUDGE = "response_nudge"  # stored on every notice of the kind, so the slug never changes


def response_nudge(facts):
    count = facts["count"]
    return Written(
        ngettext(
            "%(count)d volunteer is waiting for an answer from %(org)s",
            "%(count)d volunteers are waiting for an answer from %(org)s",
            count,
        )
        % {"count": count, "org": facts["org"]},
        ngettext(
            "One request has waited %(days)d days or more. Open the inbox to approve, decline or mark it seen.",
            "%(count)d requests have waited %(days)d days or more. Open the inbox to approve, decline or mark them seen.",
            count,
        )
        % {"count": count, "days": facts["days"]},
        ("responses:inbox", {"org": facts["slug"]}),
    )


register(
    Kind(
        RESPONSE_NUDGE,
        gettext_lazy("Volunteers waiting for an answer"),
        gettext_lazy(
            "For a nonprofit's owners, admins and coordinators: when a sign-up or role request has waited several days with no answer."
        ),
        response_nudge,
    )
)
