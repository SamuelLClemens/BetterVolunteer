"""Seed: the journal (JR1). Remy Recap (a test person) has three entries about "Evening coat sort" at Austin Neighbors Closet (a made-up nonprofit in Austin, in no launch metro): one Only me, one shared with connections (Ines Ortiz and Cleo Crew, both connected to Remy, see it; only Cleo can sign in) and one written a year ago today (the "One year ago today" card). A second day, "Quiet room tidy", carries a No photos mark and one verified hour for Ada Closet (the closet's owner, so the three new people keep their exact three hours), so photos tied to it are refused; her hours stay under the 8 that make a member Active. No photo is seeded: add one in the sandbox to try the tick "Everyone shown agreed" (docs/TESTING.md)."""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.audience.models import CONNECTED, Connection
from apps.events.models import Event, SignUp
from apps.hours.models import HourEntry
from apps.memories.models import Entry, NoPhotos
from apps.sandbox import helpers
from apps.sandbox.registry import seed

CLOSET = "Austin Neighbors Closet"
ZONE = "America/Chicago"


def _entry(user, body, day, audience, made):
    row, created = Entry.objects.get_or_create(
        user=user, body=body, defaults={"day": day, "org": day.org, "audience": audience}
    )
    if created:
        Entry.objects.filter(pk=row.pk).update(created_at=made)
    return row


@seed("The journal (JR1)", order=80)
def memories():
    closet = helpers.org(
        "ada",
        "nonprofit",
        CLOSET,
        "US",
        "Austin",
        "A made-up clothing closet for testing recaps and the day chat.",
    )
    ada, remy, cleo = helpers.user("ada"), helpers.user("remy"), helpers.user("cleo")
    now = timezone.now()
    coat = Event.objects.filter(org=closet, title="Evening coat sort").first()
    if coat is None:  # the belonging seed runs first; without it there is nothing to tie entries to
        return
    quiet, _made = Event.objects.update_or_create(
        org=closet,
        title="Quiet room tidy",
        defaults={
            "description": "A made-up day, marked No photos, for testing the journal.",
            "need": "general",
            "starts_at": now - timedelta(hours=52),
            "ends_at": now - timedelta(hours=51),
            "timezone": ZONE,
            "venue_name": f"{CLOSET} hall",
            "address": "1 Test Street",
            "city": "Austin",
            "country": "US",
            "latitude": 30.2672,
            "longitude": -97.7431,
            "capacity": 4,
            "status": "published",
            "created_by": ada,
        },
    )
    NoPhotos.objects.get_or_create(
        event=quiet, defaults={"note": "Test mark: a day with no photos"}
    )
    SignUp.objects.get_or_create(event=quiet, user=ada)
    HourEntry.objects.get_or_create(
        user=ada,
        event=quiet,
        defaults={
            "org": closet,
            "worked_on": quiet.starts_at.astimezone(ZoneInfo(ZONE)).date(),
            "minutes": 60,
            "description": "Tidied the quiet room",
            "source": "manual",
            "status": "verified",
            "decided_by": ada,
            "decided_at": quiet.ends_at,
        },
    )
    # Cleo Crew can sign in (Ines cannot), so a connection can open the shared entry from the Sign in as page.
    Connection.objects.get_or_create(asker=remy, asked=cleo, defaults={"state": CONNECTED})
    _entry(
        remy,
        "Sorted coats by size tonight. My hands are tired and I am glad I came.",
        coat,
        "only_me",
        now - timedelta(hours=20),
    )
    _entry(
        remy,
        "A quiet evening at the closet. I met kind people and learned how to fold a coat so it keeps its shape.",
        coat,
        "connections",
        now - timedelta(hours=10),
    )
    year_ago = (
        now.replace(year=now.year - 1)
        if not (now.month == 2 and now.day == 29)
        else now - timedelta(days=365)
    )
    _entry(
        remy,
        "A year ago I first signed up. I did not know where to start, and the team made it easy.",
        coat,
        "only_me",
        year_ago,
    )
