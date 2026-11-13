"""Helpers for the Find page tests (FD1): synthetic opportunities at example.com nonprofits with known times, places and attributes."""

from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.events.models import EventCause, Role, RoleSkill
from apps.events.tests.conftest import make_day

AUSTIN = (Decimal("30.267200"), Decimal("-97.743100"))
SAN_MARCOS = (Decimal("29.883300"), Decimal("-97.941100"))
DALLAS = (Decimal("32.776700"), Decimal("-96.797000"))
TEL_AVIV = (Decimal("32.085300"), Decimal("34.781800"))


def at(zone, weekday, hour, weeks=2, minutes=0):
    """UTC start of the given ISO weekday (1 Monday to 7 Sunday) `weeks` weeks ahead, at this local hour in `zone`."""
    tz = ZoneInfo(zone)
    today = timezone.now().astimezone(tz).date()
    day = today + timedelta(days=(weekday - today.isoweekday()) % 7 + 7 * weeks)
    return datetime.combine(day, time(hour, minutes), tz).astimezone(ZoneInfo("UTC"))


def day(org, title, causes=(), skills=(), **fields):
    """An opportunity in Austin (US, Chicago clock) unless the fields say otherwise; causes and one role with the skills."""
    pin = fields.pop("pin", AUSTIN)
    fields.setdefault("timezone", "America/Chicago")
    fields.setdefault("latitude", pin[0])
    fields.setdefault("longitude", pin[1])
    fields.setdefault("city", "Austin")
    event = make_day(org, title=title, **fields)
    for slug in causes:
        EventCause.objects.create(event=event, cause=slug)
    if skills:
        role = Role.objects.create(event=event, name="Helper")
        for key in skills:
            RoleSkill.objects.create(role=role, skill=key)
    return event


def titles(response):
    return [card.event.title for card in response.context["page"].cards]


def counts(response, name):
    return {value: count for value, _label, count in response.context["facets"][name]}
