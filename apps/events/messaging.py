"""A team's message to the people signed up for one day (L8b): who may send it, how often, and the notices it makes. Nothing here changes a day or a sign-up."""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.notify import services as notices
from apps.notify.kinds import DAY_MESSAGE
from apps.notify.limits import limits
from apps.orgs.services import RuleError

from .models import DayMessage, Event
from .services import may_run_days


def facts_of(event):
    """The few values a notice about this day is written from: public names and the day on the venue's own clock."""
    start = event.starts_at.astimezone(ZoneInfo(event.timezone))
    return {
        "event": event.pk,
        "org": event.org.name,
        "title": event.title,
        "day": start.date().isoformat(),
        "time": start.strftime("%H:%M"),
    }


def check(mine, event, body):
    """Raise RuleError (in words for the team) unless this person may send this text about this day now."""
    if not may_run_days(mine.role):
        raise RuleError(_("Only owners, admins and coordinators can write to a day's volunteers."))
    if event.org_id != mine.org_id or not mine.org.is_approved:
        raise RuleError(_("This day is not yours to write about."))
    if event.status != "published" or event.ends_at <= timezone.now():
        raise RuleError(_("You can write only about a day that is open and has not ended."))
    if not body:
        raise RuleError(_("Write the message first."))
    if len(body) > limits().message_length:
        raise RuleError(
            _("Keep the message to %(count)s characters or fewer.")
            % {"count": limits().message_length}
        )
    since = timezone.now() - timedelta(hours=24)
    sent = DayMessage.objects.filter(created_at__gte=since)
    if sent.filter(event=event).count() >= limits().messages_per_event:
        raise RuleError(
            _("This day has had as many messages as are allowed in 24 hours. Try again tomorrow.")
        )
    if sent.filter(event__org=event.org).count() >= limits().messages_per_org:
        raise RuleError(
            _("Your organization has sent as many messages as are allowed in 24 hours.")
        )


@transaction.atomic
def send(mine, event, body):
    """Write to everyone signed up (the sender excepted). In-app always; email follows each person's choice and the day's ceiling. Returns how many people it went to."""
    body = (body or "").strip()
    event = Event.objects.select_related("org").select_for_update().get(pk=event.pk)
    check(mine, event, body)
    people = list(event.signups.exclude(user=mine.user).values_list("user_id", flat=True))
    if not people:
        raise RuleError(_("No one has signed up yet, so there is no one to write to."))
    message = DayMessage.objects.create(
        event=event, sender=mine.user, body=body, recipients=len(people)
    )
    facts = facts_of(event)
    for user_id in people:
        notices.send(user_id, DAY_MESSAGE, key=f"m{message.pk}", message=body, **facts)
    from apps.responses import services as responses  # late: N1 listens to this module

    responses.answered_day(event, by=mine.user)
    return len(people)
