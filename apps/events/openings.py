"""The "days open near you" notice (L9): a member who joined with a city or country, and has not joined a day yet, is told once when volunteer days are open where they live. A job that runs twice tells each person once per place."""

from datetime import timedelta

from django.db.models import Count
from django.utils import timezone

from apps.accounts.models import User
from apps.notify import services as notices
from apps.notify.kinds import DAYS_OPEN

from .models import Event


def _open_days():
    return Event.objects.filter(
        org__status="approved", status="published", ends_at__gt=timezone.now()
    )


def notify():
    """Make the notices. Returns how many were made. A member with a city is told when a day is open in that city, else when one is open in their country; the key is the place, so moving on never repeats it."""
    made = 0
    by_country = dict(_open_days().values_list("country").annotate(n=Count("pk")))
    by_city = {}
    for country, city, n in (
        _open_days().exclude(city="").values_list("country", "city").annotate(n=Count("pk"))
    ):
        by_city[(country, city.strip().lower())] = n
    members = (
        User.objects.filter(start="member", is_active=True)
        .exclude(country="")
        .exclude(signups__isnull=False)
        .filter(date_joined__gte=timezone.now() - timedelta(days=90))
    )
    for user in members.iterator():
        city = (user.city or "").strip()
        count = by_city.get((user.country, city.lower())) if city else None
        if count:
            place, key = city, f"open-city-{user.country}-{city.lower()}"
        elif by_country.get(user.country):
            place, count, key = user.country, by_country[user.country], f"open-{user.country}"
        else:
            continue
        if notices.send(user.pk, DAYS_OPEN, key=key[:60], place=place, count=count):
            made += 1
    return made
