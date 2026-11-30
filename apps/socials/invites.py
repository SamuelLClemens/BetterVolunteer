"""The recap invites the crew (slice SO3): on the recap of a day, a member of a crew that signed up for that day sends an in-app notice to the other adults of the crew who were on the day, linking to the day where the social shows. Nothing is sent outside the app, no business sees who is asked, and a member who said "Not for me" is not asked again."""

from django.utils.translation import gettext as _

from apps.crews import config as crews_config
from apps.crews import rules as crew_rules
from apps.crews.models import CrewDay
from apps.notify import services as notices
from apps.notify.kinds import SOCIAL_INVITE
from apps.orgs.services import RuleError

from . import member


def crews_for(user, event):
    """The member's crews that signed up for this day (none while crews are off)."""
    if not (crews_config.crews_enabled() and crew_rules.may_use(user)):
        return []
    ids = CrewDay.objects.filter(event=event, crew__members__user=user).values("crew")
    return list(crew_rules.mine(user).filter(pk__in=ids))


def invite(user, social_pk, crew_pk):
    """Ask the crew. Returns how many were asked (the page says only that the crew was asked). Raises RuleError."""
    social = member.visible(user, social_pk)
    if social is None:
        raise RuleError(_("This social is not available."))
    crew = next((c for c in crews_for(user, social.event) if c.pk == crew_pk), None)
    if crew is None:
        raise RuleError(_("Only a crew that signed up for this day can be asked."))
    asked = 0
    for place in crew.members.select_related("user").exclude(user=user):
        other = place.user
        if (
            member.visible(other, social.pk) is None
        ):  # an adult who was there, has not said no, may see it
            continue
        sent = notices.send(
            other.pk,
            SOCIAL_INVITE,
            key=f"social-{social.pk}",
            event=social.event_id,
            title=social.event.title,
            business=social.org.name,
            crew=crew.name,
        )
        asked += bool(sent)
    return asked
