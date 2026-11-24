"""The benefit admin (G4a): staff who may only view the benefit tables read them but are offered no action and cannot approve or decline an offer; superusers do both; and the admin never adds, edits or deletes a row."""

import pytest
from django.contrib import admin
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory
from django.urls import reverse

from apps.benefits.models import Offer
from apps.orgs.tests.conftest import make_user

pytestmark = pytest.mark.django_db
ACTIONS = ("approve_selected", "decline_selected")
LIST = "admin:benefits_offer_changelist"


def staff(django_user_model, name, superuser=False):
    """A staff account; unless `superuser`, it holds only the view permission on the benefit tables."""
    user = make_user(django_user_model, name)
    user.is_staff, user.is_superuser = True, superuser
    user.save(update_fields=["is_staff", "is_superuser"])
    if not superuser:
        views = Permission.objects.filter(
            content_type__app_label="benefits", codename__startswith="view_"
        )
        user.user_permissions.add(*views)
    return user


def post(client, action, *offers):
    return client.post(
        reverse(LIST), {"action": action, "_selected_action": [offer.pk for offer in offers]}
    )


def test_a_view_only_staff_user_reads_the_lists_and_is_offered_no_action(
    client, make_offer, django_user_model
):
    make_offer(state="pending")
    client.force_login(staff(django_user_model, "viola"))
    for model in ("offer", "reservation", "ledgerentry"):
        assert client.get(reverse(f"admin:benefits_{model}_changelist")).status_code == 200
    page = client.get(reverse(LIST)).content.decode()
    assert not any(action in page for action in ACTIONS)


@pytest.mark.parametrize("action", ACTIONS)
def test_a_view_only_staff_user_cannot_decide_an_offer_by_posting_the_action(
    client, make_offer, django_user_model, action
):
    offer = make_offer(state="pending")
    client.force_login(staff(django_user_model, "viola"))
    post(client, action, offer)
    offer.refresh_from_db()
    assert (offer.state, offer.decided_by) == ("pending", None)


def test_the_actions_refuse_a_user_without_the_permission_even_when_called_directly(
    make_offer, django_user_model
):
    offer = make_offer(state="pending")
    request = RequestFactory().post("/")
    request.user = staff(django_user_model, "viola")
    model_admin = admin.site._registry[Offer]
    for action in (model_admin.approve_selected, model_admin.decline_selected):
        with pytest.raises(PermissionDenied):
            action(request, Offer.objects.filter(pk=offer.pk))
    offer.refresh_from_db()
    assert offer.state == "pending"


def test_a_superuser_approves_and_declines_from_the_admin(client, make_offer, django_user_model):
    keep, drop = make_offer(state="pending"), make_offer(state="pending", title="Free bread")
    client.force_login(staff(django_user_model, "sol", superuser=True))
    page = client.get(reverse(LIST)).content.decode()
    assert all(action in page for action in ACTIONS)
    post(client, "approve_selected", keep)
    post(client, "decline_selected", drop)
    keep.refresh_from_db()
    drop.refresh_from_db()
    assert (keep.state, drop.state) == ("approved", "rejected")
    assert (keep.decided_by.is_superuser, drop.state_note) == (
        True,
        "Declined by staff in the admin.",
    )


def test_the_admin_never_adds_edits_or_deletes_a_row(client, make_offer, django_user_model):
    offer = make_offer()
    client.force_login(staff(django_user_model, "sol", superuser=True))
    assert client.get(reverse("admin:benefits_offer_add")).status_code == 403
    change = reverse("admin:benefits_offer_change", args=[offer.pk])
    assert client.post(change, {"title": "Changed", "stock": 0}).status_code == 403
    assert client.post(reverse("admin:benefits_offer_delete", args=[offer.pk])).status_code == 403
    offer.refresh_from_db()
    assert (offer.title, offer.stock) == ("Free coffee", 10)
