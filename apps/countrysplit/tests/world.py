"""The synthetic world of the split tests (made-up people at example.com, fake numbers): CS1's two countries, plus what the split must never lose (verified and pending hours, a benefit choice, messages, a draft, notices, pictures, sealed sign-in secrets), a member in both countries, a member from the United States who joined an Israeli day, and rows tied to both countries."""

from dataclasses import dataclass
from datetime import timedelta

from allauth.mfa.models import Authenticator
from django.utils import timezone

from apps.accounts.models import User
from apps.checkin.models import CheckIn
from apps.core.tests import test_cs1_world as cs1
from apps.countrysplit import keys
from apps.countrysplit.tests.helpers import SOURCE_KEY
from apps.events.models import SignUp
from apps.levels.models import Card
from apps.levels.tests.conftest import give_hours
from apps.media.models import Image
from apps.messaging.models import Draft, Message
from apps.notify.models import Notice
from apps.orgs.models import RegistryEntry
from apps.profiles import services as profiles
from apps.rewards.models import BenefitChoice, Pledge, Redemption
from apps.social.models import Follow


@dataclass
class World:
    il: object
    us: object
    dual: object  # an Israeli member who also volunteers in the United States
    only: object  # an Israeli member with no other country
    visitor: object  # a United States member who joined an Israeli day
    lonely: object  # an Israeli member whose every row is Israeli (a purge may remove them)


def make(src_key=SOURCE_KEY):
    il, us = cs1.build("IL"), cs1.build("US")
    box = keys.fernet(src_key)
    only = User.objects.create_user("il.only@example.com", display_name="Only IL", country="IL")
    visitor = us.user
    dual = il.user
    # hours: the dual member has verified hours in both countries, the other member some of each status
    give_hours(dual, il.org, 3)
    give_hours(dual, us.org, 2, first_day=20)
    give_hours(only, il.org, 5)
    give_hours(only, il.org, 1, status="pending", first_day=30)
    give_hours(only, il.org, 1, status="declined", first_day=40)
    SignUp.objects.create(event=il.day, user=visitor)  # a United States member joins an Israeli day
    SignUp.objects.create(event=il.day, user=only)
    CheckIn.objects.create(event=il.day, user=only, checked_in_at=timezone.now(), in_method="qr")
    # what members wrote, chose and kept
    for who in (only, dual):
        profiles.profile_for(who)
        Card.objects.create(user=who, number=f"BV{who.pk:010d}")
        Notice.objects.create(user=who, kind="hours_verified", key=f"k{who.pk}", facts={"n": 1})
        BenefitChoice.objects.create(user=who, level=2, choice="claim")
        Draft.objects.create(author=who, target="u:someone", body=f"unsent words of {who.pk}")
    Message.objects.create(sender=only, recipient=dual, market="IL", body="Shalom")
    old = timezone.now() - timedelta(days=40)
    Draft.objects.filter(author=only).update(
        updated_at=old
    )  # an auto_now clock the copy must not touch
    pledge = Pledge.objects.create(
        org=il.org, category="food", address="1 Main", latitude=1, longitude=1, discount_percent=10
    )
    Redemption.objects.create(pledge=pledge, user=only, token_issued=1, discount_percent=10)
    # pictures: one a member's photo, one a nonprofit's banner nobody owns
    photo = Image.objects.create(owner=only, kind="photo", key="a" * 32, size=1234)
    banner = Image.objects.create(owner=None, kind="banner", key="b" * 32, size=567)
    profile = profiles.profile_for(only)
    profile.photo = photo
    profile.save()
    il.org.banner = banner
    il.org.save()
    # sign-in secrets sealed under the source site's key
    Authenticator.objects.create(
        user=only, type="totp", data={"secret": box.encrypt(b"JBSWY3DP").decode()}
    )
    Authenticator.objects.create(
        user=only,
        type="recovery_codes",
        data={"seed": box.encrypt(b"seedseed").decode(), "used_mask": 0},
    )
    Authenticator.objects.create(
        user=only, type="webauthn", data={"name": "key", "credential": {"id": "x"}}
    )
    lonely = User.objects.create_user(
        "il.lonely@example.com", display_name="Lonely IL", country="IL"
    )
    give_hours(lonely, il.org, 2, first_day=50)
    profiles.profile_for(lonely)
    Notice.objects.create(user=lonely, kind="hours_verified", key="lonely", facts={})
    for code, number in (("IL", "580000001"), ("IL", "580000002"), ("US", "990000009")):
        RegistryEntry.objects.create(
            country=code,
            identifier=number,
            kind=1,
            loaded_at=timezone.now().date(),
            name=f"Register {number}",
        )
    # tied to both countries: a follow across the border stays where it is; a follow inside Israel moves
    Follow.objects.create(follower=only, followee=User.objects.get(email="us.other@example.com"))
    Follow.objects.create(follower=only, followee=dual)
    return World(il=il, us=us, dual=dual, only=only, visitor=visitor, lonely=lonely)
