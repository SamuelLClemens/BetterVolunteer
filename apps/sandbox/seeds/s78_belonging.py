"""Seed: recaps, kudos, day chat, following and the calm list (SO2). Remy Recap (a test person) worked "Evening coat sort" at Austin Neighbors Closet (a made-up nonprofit in Austin, which is in no launch metro, so no thermometer or metro number moves), which ended 27 hours ago, with Ines Ortiz and Omar Haddad (supporting cast, they never sign in): each has three hours verified, a check-out and a recap, the three chose People you may have met, the team reported 46 coats sorted, Ines shared her recap with her connections, Ines and Omar sent Remy kudos and the day's chat is read only. "Closet open house" is running now: the three are signed up, its chat is open with two messages, and Remy checked in 40 minutes ago, so pressing Check out meets a recap made at check-out. Remy is connected to Ines and Omar, who show that they are going, and follows the closet. Nobody who existed before gets an hour and each new person has 3 hours, under the 8 that make a member Active, so the Clock's lines do not change."""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.audience.models import CONNECTED, Connection
from apps.belonging.models import ChatMessage, DayOutcome, Kudos, OrgFollow, Recap
from apps.belonging.models import Preference as GoingChoice
from apps.checkin.models import CheckIn
from apps.events.models import Event, SignUp
from apps.hours.models import HourEntry
from apps.sandbox import helpers
from apps.sandbox.registry import seed
from apps.social import services as social

CLOSET = "Austin Neighbors Closet"
ZONE = "America/Chicago"
MINUTES = 180  # three hours each


def _day(org, title, start, end, places):
    found, _made = Event.objects.update_or_create(
        org=org,
        title=title,
        defaults={
            "description": "A made-up volunteer day for testing recaps and the day chat.",
            "need": "general",
            "starts_at": start,
            "ends_at": end,
            "timezone": ZONE,
            "venue_name": f"{CLOSET} hall",
            "address": "1 Test Street",
            "city": "Austin",
            "country": "US",
            "latitude": 30.2672,
            "longitude": -97.7431,
            "capacity": places,
            "status": "published",
            "created_by": org.memberships.first().user,
        },
    )
    return found


def _worked(person, day, closet, ada, shared="only_me"):
    """The person signed up, worked the day, checked out, had three hours verified and has a recap of it."""
    SignUp.objects.get_or_create(event=day, user=person)
    entry, _made = HourEntry.objects.get_or_create(
        user=person,
        event=day,
        defaults={
            "org": closet,
            "worked_on": day.starts_at.astimezone(ZoneInfo(ZONE)).date(),
            "minutes": MINUTES,
            "description": "Sorted coats",
            "source": "manual",
            "status": "verified",
            "decided_by": ada,
            "decided_at": day.ends_at,
        },
    )
    CheckIn.objects.get_or_create(
        user=person,
        event=day,
        defaults={
            "checked_in_at": day.starts_at,
            "checked_out_at": day.ends_at,
            "in_method": "qr",
            "out_method": "qr",
            "in_inside": True,
            "out_inside": True,
            "outcome": "verified",
            "entry": entry,
        },
    )
    Recap.objects.get_or_create(
        user=person,
        event=day,
        defaults={"checked_out_at": day.ends_at, "shared_with": shared},
    )


def _say(day, author, body, when):
    message, made = ChatMessage.objects.get_or_create(event=day, author=author, body=body)
    if made:
        ChatMessage.objects.filter(pk=message.pk).update(created_at=when)


@seed("Recaps, kudos, day chat, following and the calm list (SO2)", order=78)
def belonging():
    closet = helpers.org(
        "ada",
        "nonprofit",
        CLOSET,
        "US",
        "Austin",
        "A made-up clothing closet for testing recaps and the day chat.",
    )
    ada = helpers.user("ada")
    remy, ines, omar = (helpers.user(key) for key in ("remy", "ines", "omar"))
    now = timezone.now()
    done = _day(
        closet, "Evening coat sort", now - timedelta(hours=30), now - timedelta(hours=27), 12
    )
    running = _day(
        closet, "Closet open house", now - timedelta(hours=1), now + timedelta(hours=11), 20
    )
    for person in (remy, ines, omar):
        social.set_discoverable(person, True)
    _worked(remy, done, closet, ada)
    _worked(ines, done, closet, ada, shared="connections")
    _worked(omar, done, closet, ada)
    Kudos.objects.get_or_create(
        giver=ines, receiver=remy, event=done, defaults={"kind": "teammate"}
    )
    Kudos.objects.get_or_create(giver=omar, receiver=remy, event=done, defaults={"kind": "thanks"})
    DayOutcome.objects.get_or_create(
        event=done, defaults={"count": 46, "what": "coats sorted", "recorded_by": ada}
    )
    _say(
        done,
        ines,
        "Thank you all for sorting so many coats tonight.",
        done.ends_at - timedelta(minutes=40),
    )
    _say(done, omar, "Happy to come again next week.", done.ends_at - timedelta(minutes=25))
    _say(done, remy, "Same here. See you at the open house.", done.ends_at - timedelta(minutes=10))
    for person in (remy, ines, omar):
        SignUp.objects.get_or_create(event=running, user=person)
    CheckIn.objects.get_or_create(  # Remy checked in without location 40 minutes ago: pressing Check out now stays over 15 minutes
        user=remy,
        event=running,
        defaults={
            "checked_in_at": now - timedelta(minutes=40),
            "in_method": "location",
            "flags": ["no_position"],
            "outcome": "open",
        },
    )
    _say(running, ines, "Hi everyone, I am at the side door.", now - timedelta(minutes=50))
    _say(running, omar, "On my way, about ten minutes.", now - timedelta(minutes=35))
    for friend in (ines, omar):
        Connection.objects.get_or_create(asker=remy, asked=friend, defaults={"state": CONNECTED})
        GoingChoice.objects.update_or_create(user=friend, defaults={"show_going": True})
    OrgFollow.objects.get_or_create(user=remy, org=closet)
