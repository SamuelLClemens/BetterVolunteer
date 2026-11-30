"""The rules of waivers (slice C14): who may publish a version or require one for a day, when a person may join, and what counts as accepting. Everything is a no-op while the switch is off."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.orgs.services import RuleError

from . import config
from .models import Acceptance, DayWaiver, Waiver

EDITORS = ("owner", "admin")


def _may_edit(role):
    return role in EDITORS


def current(org):
    """The organization's current (highest numbered) waiver, or None."""
    return Waiver.objects.filter(org=org).first()


def needed(event):
    """The waiver a volunteer must accept to join this day, or None when it asks for none."""
    if not config.enabled() or not DayWaiver.objects.filter(event=event).exists():
        return None
    return current(event.org)


def accepted(user, event):
    """True when the day asks for no waiver or the person accepted its current version."""
    waiver = needed(event)
    return waiver is None or Acceptance.objects.filter(user=user, waiver=waiver).exists()


def check(user, event):
    """Refuse joining a day whose current waiver the person has not accepted."""
    if not accepted(user, event):
        raise RuleError(_("Read and accept this day's waiver before you join."))


def publish(actor_role, org, user, title, body):
    """Add the next numbered version (owners and admins). Earlier versions and their acceptances stay."""
    if not _may_edit(actor_role):
        raise RuleError(_("Only an owner or an admin can change the waiver."))
    title, body = (title or "").strip(), (body or "").strip()
    if not title or not body:
        raise RuleError(_("Write a title and the waiver text."))
    if len(title) > config.title_max() or len(body) > config.body_max():
        raise RuleError(_("The title or the text is too long."))
    with transaction.atomic():
        last = Waiver.objects.select_for_update().filter(org=org).aggregate(n=Max("number"))["n"]
        return Waiver.objects.create(
            org=org, number=(last or 0) + 1, title=title, body=body, created_by=user
        )


def set_required(actor_role, user, event, on):
    """Require the organization's current waiver for a day, or stop requiring it (owners and admins)."""
    if not _may_edit(actor_role):
        raise RuleError(_("Only an owner or an admin can change the waiver."))
    if on:
        if current(event.org) is None:
            raise RuleError(_("Publish a waiver before a day can require it."))
        DayWaiver.objects.get_or_create(event=event, defaults={"set_by": user})
    else:
        DayWaiver.objects.filter(event=event).delete()


def accept(user, waiver, full_name, typed_date):
    """Save the acceptance of the CURRENT version: a typed full name and today's date (one day of slack for time zones)."""
    if current(waiver.org) is None or current(waiver.org).pk != waiver.pk:
        raise RuleError(_("The waiver changed. Read the new version and accept it."))
    name = " ".join((full_name or "").split())
    if len(name) < 2 or len(name) > 120:
        raise RuleError(_("Type your full name."))
    today = timezone.now().date()
    slack = timedelta(days=config.date_slack())
    if typed_date is None or abs(typed_date - today) > slack:
        raise RuleError(_("Type today's date."))
    try:
        with transaction.atomic():
            return Acceptance.objects.get_or_create(
                user=user, waiver=waiver, defaults={"full_name": name, "typed_date": typed_date}
            )[0]
    except IntegrityError:
        return Acceptance.objects.get(user=user, waiver=waiver)
