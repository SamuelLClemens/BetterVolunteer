"""Seed: the professional side (G11). Sam Seasoned (80 verified days at Harvest Table and at Riverside Garden) shares his verified hours with Public and his endorsements and recommendations with Connections; one declined recommendation from Gus (never shown anywhere) proves it stays hidden. One live record link is made with a fixed sandbox token (the address below), showing hours and recommendations without the name, and one expired link proves an old address shows nothing. All values are made up."""

import hashlib
from datetime import timedelta

from django.utils import timezone

from apps.audience.models import CONNECTIONS, PUBLIC
from apps.orgs.models import Organization
from apps.professional import parts
from apps.professional.models import PartAudience, RecordLink
from apps.ratings.models import Endorsement
from apps.sandbox import helpers
from apps.sandbox.registry import seed

LIVE_ADDRESS = (
    "sandbox-record-link-live"  # made up; the sandbox address is /record/sandbox-record-link-live/
)
EXPIRED_ADDRESS = "sandbox-record-link-expired"


def _link(user, token, note, expires_at):
    RecordLink.objects.update_or_create(
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        defaults={
            "user": user,
            "parts": [parts.HOURS, parts.RECOMMENDATIONS],
            "show_name": False,
            "note": note,
            "expires_at": expires_at,
            "revoked_at": None,
        },
    )


@seed("The professional side: audiences and record links (G11)", order=80)
def professional():
    sam, gus = helpers.user("seasoned"), helpers.user("gus")
    garden = Organization.objects.get(name="Riverside Garden Collective")
    for key, audience in (
        (parts.HOURS, PUBLIC),
        (parts.ENDORSEMENTS, CONNECTIONS),
        (parts.RECOMMENDATIONS, CONNECTIONS),
    ):
        PartAudience.objects.update_or_create(user=sam, key=key, defaults={"audience": audience})
    Endorsement.objects.get_or_create(
        org=garden,
        volunteer=sam,
        endorser=gus,
        defaults={
            "endorser_role": "owner",
            "skills": ["teamwork"],
            "recommendation": "A hidden recommendation that no page or link may show.",
            "status": "declined",
            "decided_at": timezone.now(),
        },
    )
    now = timezone.now()
    _link(sam, LIVE_ADDRESS, "For the interview", now + timedelta(days=30))
    _link(sam, EXPIRED_ADDRESS, "Old link", now - timedelta(days=1))
