"""What one recap page shows (SO2): who else was there (a count), what the team reports the day came to, the people met with one-tap kudos, what to do next, and who sees this recap. Everything is read when the page opens, so a recap fills in as others check out and hours are verified."""

from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.checkin.models import CheckIn
from apps.core import markets
from apps.crews import sharing
from apps.home import feed
from apps.social import meet

from . import access, config, kudos, people, recaps
from .models import DayOutcome


def context(request, recap):
    """The template context of one recap, for its own member."""
    user, event = recap.user, recap.event
    sent = kudos.sent_kinds(user, event)
    persons = [
        {"card": card, "sent": config.kudos_label(sent.get(card.pk, ""))}
        for card in people.met_on(user, event)
    ]
    link = request.build_absolute_uri(reverse("events:detail", kwargs={"pk": event.pk}))
    text = _("I volunteered with %(org)s: %(day)s. Join me: %(link)s") % {
        "org": event.org.name,
        "day": event.title,
        "link": link,
    }
    others = (
        CheckIn.objects.filter(event=event, outcome__in=recaps.OUTCOMES).exclude(user=user).count()
    )
    return {
        "recap": recap,
        "event": event,
        "org": event.org,
        "others": others,
        "outcome": DayOutcome.objects.filter(event=event).first(),
        "persons": persons,
        "findable": meet.is_discoverable(user),
        "kudos_on": access.may_kudos(user),
        "kinds": config.kudos_kinds(),
        "received": kudos.received(user, event),
        "next_days": feed.open_days(user, timezone.now(), markets.of(request))[
            : config.recap_next_days()
        ],
        "share_links": sharing.links(text, _("A volunteer day I joined")),
        "shared": recap.shared_with,
    }
