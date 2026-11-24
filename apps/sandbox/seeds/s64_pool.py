"""Seed: the Harvest Table Food Bank is a referral partner for the Community Pool (G6), so Cora, who owns it, can nominate a member from its Volunteers page. Nothing else is made: the test lines in docs/TESTING.md walk the rest (the nomination, the donation and the saved choice) with the sign-in people."""

from apps.benefits.models import ReferralPartner
from apps.orgs.models import Organization
from apps.sandbox import helpers
from apps.sandbox.registry import seed


@seed("community pool: a referral partner", order=64)
def referral_partner():
    food_bank = Organization.objects.get(name="Harvest Table Food Bank", kind="nonprofit")
    ReferralPartner.objects.get_or_create(
        org=food_bank, defaults={"granted_by": helpers.user("staff")}
    )
