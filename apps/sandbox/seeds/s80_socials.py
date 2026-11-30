"""Seed: an after-good social (SO3). Corner Bookshop (a made-up partner business, owner Rita) hosts a social at its shop, starting 20 hours from now, after "Evening coat sort" at Austin Neighbors Closet; the closet's owner Ada has accepted it, so Remy Recap, Ines Ortiz and Omar Haddad (who worked that day) see it on the day's page and in their recap, with room for 10 and one sponsored line, and an Austin crew of the three lets Remy ask the crew. Nobody replies yet. Nobody gets an hour or a check-in, so the Clock's lines do not change; Austin is in no launch metro."""

from datetime import timedelta

from django.utils import timezone

from apps.crews.models import Crew, CrewDay, CrewMember
from apps.crews.rules import new_token
from apps.events.models import Event
from apps.orgs.models import Organization
from apps.rewards.models import Pledge
from apps.sandbox import helpers
from apps.sandbox.registry import seed
from apps.socials.models import Social

CLOSET = "Austin Neighbors Closet"
DAY = "Evening coat sort"
CREW = "Closet regulars"


def _pledge(shop, owner):
    Pledge.objects.get_or_create(
        org=shop,
        defaults={
            "category": "culture",
            "address": "3 Test Street, Austin",
            "latitude": "30.2680",
            "longitude": "-97.7430",
            "discount_percent": 5,
            "accepted_by": owner,
        },
    )


@seed("After-good social: a bookshop hosts after a day, the closet accepted (SO3)", order=80)
def socials():
    shop = Organization.objects.get(name="Corner Bookshop", kind="business")
    owner = helpers.user("rita")
    ada = helpers.user("ada")
    _pledge(shop, owner)
    day = Event.objects.get(org__name=CLOSET, org__kind="nonprofit", title=DAY)
    Social.objects.update_or_create(
        event=day,
        org=shop,
        defaults={
            "created_by": owner,
            "starts_at": timezone.now() + timedelta(hours=20),
            "place": "Corner Bookshop reading corner, 3 Test Street",
            "capacity": 10,
            "perk": "A free hot drink for each guest (made-up offer).",
            "alcohol": False,
            "state": "accepted",
            "decided_by": ada,
            "decided_at": timezone.now(),
        },
    )
    crew = Crew.objects.filter(name=CREW).first() or Crew.objects.create(
        name=CREW, created_by=helpers.user("remy"), invite_token=new_token()
    )
    for key in ("remy", "ines", "omar"):
        CrewMember.objects.get_or_create(crew=crew, user=helpers.user(key))
    CrewDay.objects.get_or_create(
        crew=crew, event=day, defaults={"signed_by": helpers.user("remy")}
    )
