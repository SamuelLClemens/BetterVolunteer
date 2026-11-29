"""Seed: the Impact and Donate page (DN1). Ten past volunteer days of Harvest Table Food Bank, each with one short verified entry from Gus (a made-up coordinator: no new person), so "Volunteer days done" reaches ten and prints while the nonprofit, member and benefit totals stay under ten and read "Fewer than 10"."""

from datetime import timedelta

from django.utils import timezone

from apps.events.models import Event
from apps.hours.models import HourEntry
from apps.orgs.models import Organization
from apps.sandbox import helpers
from apps.sandbox.registry import seed

COUNT = 10
ZONE = "America/New_York"


@seed("Impact page: ten past volunteer days (DN1)", order=89)
def impact():
    food = Organization.objects.get(name="Harvest Table Food Bank", kind="nonprofit")
    owner = food.memberships.first().user
    gus = helpers.user("gus")
    for number in range(1, COUNT + 1):
        ago = 20 + 3 * number  # distinct days, all in the past
        event, _made = Event.objects.update_or_create(
            org=food,
            title=f"Impact sandbox day {number:02d}",
            defaults={
                "description": "A made-up past volunteer day for the Impact page.",
                "need": "general",
                "starts_at": helpers.at(-ago, 9, ZONE),
                "ends_at": helpers.at(-ago, 12, ZONE),
                "timezone": ZONE,
                "venue_name": "Harvest Table hall",
                "address": "1 Test Street",
                "city": "Brooklyn",
                "country": "US",
                "latitude": 40.6782,
                "longitude": -73.9442,
                "capacity": 12,
                "status": "published",
                "created_by": owner,
            },
        )
        HourEntry.objects.get_or_create(
            user=gus,
            org=food,
            event=event,
            defaults={
                "worked_on": timezone.localdate() - timedelta(days=ago),
                "minutes": 20,
                "description": "Packing boxes",
                "status": "verified",
                "decided_by": owner,
                "decided_at": timezone.now(),
            },
        )
