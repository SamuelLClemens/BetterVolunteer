"""The Community Pool in the admin and in "Download my data" (G6): only superusers make a nonprofit a referral partner (a business is refused) and nobody deletes the role; staff read nominations without the member; and a member's download lists the nominations made for them."""

import pytest
from django.urls import reverse

from apps.accounts import services as accounts
from apps.benefits import referral
from apps.benefits.models import Nomination, ReferralPartner

from .conftest import NOON
from .test_admin import staff

pytestmark = pytest.mark.django_db


def test_only_a_superuser_makes_a_nonprofit_a_referral_partner(
    client, django_user_model, org, shop
):
    add = reverse("admin:benefits_referralpartner_add")
    client.force_login(staff(django_user_model, "viola"))  # may only view
    assert client.get(reverse("admin:benefits_referralpartner_changelist")).status_code == 200
    assert client.get(add).status_code == 403
    boss = staff(django_user_model, "sue", superuser=True)
    client.force_login(boss)
    form = {"since_0": "2026-01-01", "since_1": "00:00:00"}
    client.post(add, {"org": shop.pk, **form})  # a business: refused, nothing saved
    assert ReferralPartner.objects.count() == 0
    client.post(add, {"org": org.pk, **form})
    assert ReferralPartner.objects.get().granted_by == boss


def test_nobody_deletes_the_role_through_the_admin(client, django_user_model, partner):
    client.force_login(staff(django_user_model, "sue", superuser=True))
    change = reverse("admin:benefits_referralpartner_change", args=[partner.pk])
    assert client.get(change).status_code == 200
    delete = reverse("admin:benefits_referralpartner_delete", args=[partner.pk])
    assert client.get(delete).status_code == 403


def test_staff_read_nominations_without_the_member(
    client, django_user_model, partner, org, owner, members
):
    (vera,) = members(1)
    vera.display_name = "Vera Quillfeather"  # a name no page of the admin could contain by chance
    vera.save(update_fields=["display_name"])
    referral.offer(owner, org, vera.email, NOON)
    row = Nomination.objects.get()
    client.force_login(staff(django_user_model, "sue", superuser=True))
    listing = client.get(reverse("admin:benefits_nomination_changelist")).content.decode()
    detail = client.get(reverse("admin:benefits_nomination_change", args=[row.pk])).content.decode()
    assert "City Shelter" in listing and "City Shelter" in detail
    assert vera.email not in listing + detail and "Quillfeather" not in listing + detail
    assert client.post(reverse("admin:benefits_nomination_add")).status_code == 403


def test_download_my_data_lists_the_nominations_made_for_the_member(partner, org, owner, members):
    vera, walt = members(2)
    referral.offer(owner, org, vera.email, NOON)
    referral.respond(vera, Nomination.objects.get(), "accept", NOON)
    mine = accounts.export_data(vera)["benefits"]["nominations"]
    assert [(row["nonprofit"], row["state"]) for row in mine] == [("City Shelter", "active")]
    assert accounts.export_data(walt)["benefits"]["nominations"] == []
