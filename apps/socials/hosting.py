"""Hosting a social (slice SO3): a partner business (an approved business with a live pledge) proposes a social tied to a day of a nonprofit in its own country; the nonprofit's runners accept or decline it; the business may cancel. The social starts after the day ends and within `window_hours_after_day` of it, so a past day can host a social that has not started. Nothing about people is read here."""

import re
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.events import services as events
from apps.events.models import Event
from apps.orgs import services as orgs
from apps.orgs.services import RuleError
from apps.rewards import pledges

from . import config
from .models import Social

LINK = re.compile(
    r"(https?:|www\.|@|\b[\w-]+\.(com|org|net|io|co|il|app|me|info)\b)", re.IGNORECASE
)


def partner(org):
    """An approved business with a live pledge: the only kind that hosts."""
    pledge = pledges.current(org)
    return org.kind == "business" and org.is_approved and bool(pledge and pledge.live)


def may_host(user, org):
    return bool(
        config.socials_enabled() and partner(org) and orgs.may_edit(orgs.role_of(user, org))
    )


def may_decide(user, org):
    """The nonprofit's runners (owner, admin and the roles that run days) accept or decline."""
    return bool(
        config.socials_enabled()
        and events.runs_days(org)
        and events.may_run_days(orgs.role_of(user, org))
    )


def window_for(event):
    """The earliest and the latest start of a social of this day."""
    now = timezone.now()
    earliest = max(event.ends_at, now + timedelta(hours=config.lead_hours()))
    return earliest, event.ends_at + timedelta(hours=config.window_hours())


def pickable_days(org):
    """The days a business may pick: published days of approved nonprofits in its country that can still host a social."""
    now = timezone.now()
    lead = timedelta(hours=config.lead_hours())
    rows = Event.objects.filter(
        status="published",
        country=org.country,
        org__kind="nonprofit",
        org__status="approved",
        starts_at__lt=now + timedelta(days=config.pick_days_ahead()),
        ends_at__gt=now + lead - timedelta(hours=config.window_hours()),
    ).select_related("org")
    return list(rows.order_by("starts_at", "id")[: config.pick_max()])


def _plain(text, limit, what):
    text = " ".join(text.split())
    if len(text) > limit:
        raise RuleError(
            _("%(what)s is too long (at most %(limit)d characters).")
            % {"what": what, "limit": limit}
        )
    if LINK.search(text):
        raise RuleError(
            _("%(what)s may not contain a web address or an email address.") % {"what": what}
        )
    return text


@transaction.atomic
def create(user, org, event_id, *, starts_at, place, capacity, perk="", alcohol=False):
    """Propose a social. Raises RuleError, with words for the person, for anything the rules refuse."""
    if not may_host(user, org):
        raise RuleError(
            _("Only an owner or admin of a business with the pledge can host a social.")
        )
    event = next((day for day in pickable_days(org) if day.pk == event_id), None)
    if event is None:
        raise RuleError(_("Pick one of the days in the list."))
    low, high = window_for(event)
    if not low <= starts_at <= high:
        raise RuleError(
            _(
                "The social must start after the day ends and within %(hours)d hours of it, and not too soon."
            )
            % {"hours": config.window_hours()}
        )
    place = _plain(place, config.place_max(), _("The place"))
    if not place:
        raise RuleError(_("Say where the social is."))
    fewest, most = config.capacity_range()
    if not fewest <= capacity <= most:
        raise RuleError(
            _("The size of a social is between %(low)d and %(high)d people.")
            % {"low": fewest, "high": most}
        )
    perk = _plain(perk, config.perk_max(), _("The offer")) if perk.strip() else ""
    if perk and not config.sponsored_enabled():
        raise RuleError(_("Offers are switched off."))
    if alcohol and not config.alcohol_enabled():
        raise RuleError(_("Socials that serve alcohol are switched off."))
    if (
        Social.objects.filter(event=event, org=org)
        .exclude(state__in=("declined", "cancelled"))
        .exists()
    ):
        raise RuleError(_("Your business already has a social for this day."))
    return Social.objects.create(
        event=event,
        org=org,
        created_by=user,
        starts_at=starts_at,
        place=place,
        capacity=capacity,
        perk=perk,
        alcohol=alcohol,
    )


@transaction.atomic
def cancel(user, org, pk):
    """The business takes its social back; replies stay until their keep period ends."""
    social = Social.objects.select_for_update().filter(pk=pk, org=org).first()
    if social is None or not orgs.may_edit(orgs.role_of(user, org)):
        raise RuleError(_("That social is not yours to cancel."))
    if social.state in ("proposed", "accepted"):
        social.state = "cancelled"
        social.save(update_fields=["state"])
    return social


@transaction.atomic
def decide(user, org, pk, accept):
    """The nonprofit accepts or declines a proposal made for one of its days. Accepting needs the social to still be ahead."""
    social = Social.objects.select_for_update().filter(pk=pk, event__org=org).first()
    if social is None or not may_decide(user, org):
        raise RuleError(_("That social is not yours to decide."))
    if social.state != "proposed":
        raise RuleError(_("This social was already decided."))
    if accept and social.starts_at <= timezone.now():
        raise RuleError(_("This social has already started."))
    social.state = "accepted" if accept else "declined"
    social.decided_by, social.decided_at = user, timezone.now()
    social.save(update_fields=["state", "decided_by", "decided_at"])
    return social
