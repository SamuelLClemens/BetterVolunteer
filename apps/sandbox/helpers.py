"""Small builders the seed files share: a made-up user, an organization with its owner, a time in a venue's own clock."""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.notify.models import Recipient
from apps.orgs import services as orgs
from apps.orgs.models import Membership, Organization

from .people import BY_KEY


def user(key):
    """The made-up user for a person key, created on the first call and updated after (same names every run)."""
    person = BY_KEY[key]
    model = get_user_model()
    found = model.objects.filter(email=person.email).first()
    if found is None:
        found = model.objects.create_user(person.email, display_name=person.name)
    found.display_name, found.city, found.country = person.name, person.city, person.country
    found.start, found.is_staff = person.start, person.staff
    found.is_superuser = person.staff  # the admin needs it; staff are made-up too
    found.adult_confirmed_at = found.adult_confirmed_at or timezone.now()
    found.save()
    EmailAddress.objects.update_or_create(
        user=found, email=person.email, defaults={"verified": True, "primary": True}
    )
    Recipient.objects.update_or_create(user=found, defaults={"language": person.language})
    return found


def org(owner_key, kind, name, country, city, summary, description="", role="owner"):
    """An approved organization run by the person `owner_key` (found by name and kind, so a second run adds nothing)."""
    owner = user(owner_key)
    found = Organization.objects.filter(kind=kind, name=name).first()
    if found is None:
        found = Organization.objects.create(
            kind=kind, name=name, slug=orgs.new_slug(name, kind), country=country, city=city
        )
    found.summary, found.description = summary, description
    found.status, found.reviewed_at, found.reviewed_by = "approved", timezone.now(), None
    found.contact_email = ""
    found.save()
    Membership.objects.get_or_create(org=found, user=owner, defaults={"role": role})
    return found


def at(days_ahead, hour, tz):
    """The UTC moment of `hour` o'clock in `tz`, `days_ahead` days from today (negative: in the past)."""
    local_day = timezone.now().astimezone(ZoneInfo(tz)).date() + timedelta(days=days_ahead)
    return datetime.combine(local_day, time(hour), tzinfo=ZoneInfo(tz)).astimezone(ZoneInfo("UTC"))
