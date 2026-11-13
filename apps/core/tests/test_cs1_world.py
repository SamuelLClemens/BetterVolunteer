"""CS1 test world: one set of synthetic rows for each country (made-up names at example.com, fake numbers), so the guard can ask an instance of one country about the other's."""

from dataclasses import dataclass
from datetime import date, timedelta

from allauth.account.models import EmailAddress
from django.utils import timezone

from apps.accounts.models import User
from apps.events.tests.conftest import make_day
from apps.jobs.models import JobOpening
from apps.messaging.models import Message, NonprofitInvite, QueuedMessage
from apps.nearme.models import OrgPlace, SavedSearch
from apps.orgs import services
from apps.orgs.models import Enrichment, RegistryClaim, RemovalRequest
from apps.orgs.tests.conftest import DETAILS
from apps.profiles import services as profiles
from apps.sponsors.models import Sponsor
from apps.waitlist.models import Entry

COUNTRIES = ("US", "IL")
NUMBER = {"US": "990000001", "IL": "589990019"}  # the fake register entries of the orgs conftest
CITY = {"US": "Austin", "IL": "Tel Aviv"}


@dataclass
class Side:
    """Everything one country owns in the test world."""

    code: str
    user: object = None
    org: object = None
    day: object = None
    job: object = None
    message: object = None
    handle: str = ""
    search: object = None  # FD1: the member's saved Find search
    name: str = ""  # a word that appears on this country's pages only


def build(code):
    word = f"Zz{code}"  # no page of the other country says it
    user = User.objects.create_user(
        f"{code.lower()}.member@example.com", display_name=f"Member {word}", country=code
    )
    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
    org = services.register(
        user, {**DETAILS, "name": f"Org {word}", "country": code, "city": CITY[code]}
    )
    services.review(org, "approved", None)
    side = Side(code=code, user=user, org=org, name=word)
    side.day = make_day(org, title=f"Day {word}", country=code, city=CITY[code])
    side.job = JobOpening.objects.create(
        org=org, title=f"Job {word}", summary="Help.", country=code, kind="volunteer",
        expires_on=date.today() + timedelta(days=30),
    )  # fmt: skip
    profile = profiles.profile_for(user)
    profile.visibility = "public"
    profile.save()
    side.handle = profile.handle
    other = User.objects.create_user(
        f"{code.lower()}.other@example.com", display_name="Other", country=code
    )
    side.search = SavedSearch.objects.create(user=user, country=code, query="cause=food")
    side.message = Message.objects.create(
        sender=other, recipient=user, market=code, body=f"Hello {word}"
    )
    OrgPlace.objects.update_or_create(
        org=org, defaults={"country": code, "latitude": 1.0, "longitude": 1.0}
    )
    number = NUMBER[code]
    now = timezone.now()
    RegistryClaim.objects.create(org=org, country=code, identifier=number, state="matched")
    Enrichment.objects.create(
        country=code, identifier=number, fetched_at=now, mission=f"We help {word}"
    )
    RemovalRequest.objects.create(country=code, identifier=number)
    QueuedMessage.objects.create(
        sender=other, country=code, identifier=number, org_name=word, body="Hi"
    )
    NonprofitInvite.objects.create(country=code, identifier=number)
    Sponsor.objects.create(
        name=f"Sponsor {word}", headline=f"Headline {word}", url="https://example.com/",
        market=code, on_home=True, active=True,
        starts_on=date.today() - timedelta(days=1), ends_on=date.today() + timedelta(days=30),
    )  # fmt: skip
    Entry.objects.create(
        email=f"{code.lower()}.wait@example.com", door="volunteer", country=code, language="en",
        org_name=word, consent_version="1", consent_at=now,
    )  # fmt: skip
    return side
