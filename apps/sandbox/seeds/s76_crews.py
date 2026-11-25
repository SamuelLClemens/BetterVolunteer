"""Seed: crews and bring a buddy (SO1). Brooklyn Pantry Pals (Priya Patel started it; Cleo Crew and Marco Silva are in it) signed up for "Saturday shelf stocking": Priya is signed up and a place is held for Cleo and for Marco with 20 hours left. On "Sunday soup prep" the place held for Marco ran out an hour ago and has not been marked yet, with Cleo waiting for a place: the Clock's "Crews: lapse held places whose time has passed" marks it and moves Cleo in. "Coat sorting" is free for the owner's own crew and buddy steps. The days are at Brooklyn Neighbors Pantry (NP3), whose volunteer list no test step lists. Nobody gets an hour and no offer is touched."""

from datetime import timedelta

from django.utils import timezone

from apps.crews.models import Crew, CrewDay, CrewMember, Hold
from apps.events.models import Event, SignUp
from apps.notify import services as notices
from apps.notify.kinds import CREW_DAY_HELD
from apps.orgs.models import Organization
from apps.sandbox import helpers
from apps.sandbox.registry import seed
from apps.volunteers.models import DayWaiter

PANTRY = "Brooklyn Neighbors Pantry"
CREW = "Brooklyn Pantry Pals"
LINK = "pantry-pals-sandbox-link"  # a made-up invitation secret, for the test list only
ZONE = "America/New_York"
DAYS = [  # (title, days ahead, hour, places): no roles, so crews and buddies may hold places
    ("Saturday shelf stocking", 10, 9, 6),
    ("Sunday soup prep", 11, 10, 3),
    ("Coat sorting", 13, 14, 8),
]


def _day(pantry, title, ahead, hour, places):
    event, _made = Event.objects.update_or_create(
        org=pantry,
        title=title,
        defaults={
            "description": "A made-up volunteer day for testing crews.",
            "need": "general",
            "starts_at": helpers.at(ahead, hour, ZONE),
            "ends_at": helpers.at(ahead, hour + 3, ZONE),
            "timezone": ZONE,
            "venue_name": f"{PANTRY} hall",
            "address": "1 Test Street",
            "city": "Brooklyn",
            "country": "US",
            "latitude": 40.6782,
            "longitude": -73.9442,
            "capacity": places,
            "status": "published",
            "created_by": pantry.memberships.first().user,
        },
    )
    return event


def _crew_day(crew, event, tapper, held, expires):
    """The crew signed up for the day: the tapper is signed up, a place is held for each member in `held` until `expires`."""
    day, _made = CrewDay.objects.get_or_create(
        crew=crew, event=event, defaults={"signed_by": tapper}
    )
    SignUp.objects.get_or_create(user=tapper, event=event)
    Hold.objects.get_or_create(
        kind="crew",
        event=event,
        user=tapper,
        crew_day=day,
        defaults={"state": "joined", "expires_at": expires, "settled_at": timezone.now()},
    )
    for person in held:
        row, made = Hold.objects.get_or_create(
            kind="crew", event=event, user=person, crew_day=day, defaults={"expires_at": expires}
        )
        if made:  # a hold lasts 24 hours: it was made 24 hours before it ends
            Hold.objects.filter(pk=row.pk).update(created_at=expires - timedelta(hours=24))
    return day


@seed("Crews and bring a buddy (SO1)", order=76)
def crews():
    pantry = Organization.objects.get(name=PANTRY, kind="nonprofit")
    cleo, priya, marco, tess = (helpers.user(key) for key in ("cleo", "priya", "marco", "tess"))
    saturday, sunday, _coats = (_day(pantry, *row) for row in DAYS)
    crew, _made = Crew.objects.get_or_create(
        name=CREW, defaults={"created_by": priya, "invite_token": LINK}
    )
    for person in (priya, cleo, marco):
        CrewMember.objects.get_or_create(crew=crew, user=person)
    now = timezone.now()
    first = _crew_day(crew, saturday, priya, [cleo, marco], now + timedelta(hours=20))
    _crew_day(crew, sunday, priya, [marco], now - timedelta(hours=1))
    SignUp.objects.get_or_create(
        user=tess, event=sunday
    )  # the day was full while Marco's place was held
    DayWaiter.objects.get_or_create(user=cleo, event=sunday)
    notices.send(
        cleo.pk,
        CREW_DAY_HELD,
        key=f"crewday-{first.pk}",
        event=saturday.pk,
        title=saturday.title,
        crew=CREW,
        hours=24,
    )
