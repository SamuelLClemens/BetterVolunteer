"""Admin tests: only staff reach the review list, and approving records who decided and when."""

import pytest
from django.urls import reverse

from apps.orgs.models import Organization


@pytest.fixture
def pending(org):
    org.status = "pending"
    org.save()
    return org


def test_the_review_list_is_for_staff_only(client, pending, owner):
    url = reverse("admin:orgs_organization_changelist")
    assert client.get(url).status_code == 302
    client.force_login(owner)
    assert client.get(url).status_code == 302  # signed in but not staff: sent to the admin login


def test_the_approve_action_publishes_the_page_and_records_the_reviewer(
    client, pending, django_user_model
):
    boss = django_user_model.objects.create_superuser("boss@example.com")
    client.force_login(boss)
    response = client.post(
        reverse("admin:orgs_organization_changelist"),
        {"action": "approve", "_selected_action": [pending.pk]},
    )
    assert response.status_code == 302
    pending.refresh_from_db()
    assert pending.status == "approved" and pending.reviewed_by == boss and pending.reviewed_at
    assert client.get(pending.get_absolute_url()).status_code == 200


def test_rejecting_with_a_note_through_the_edit_form_is_recorded(
    client, pending, django_user_model
):
    boss = django_user_model.objects.create_superuser("boss@example.com")
    client.force_login(boss)
    form = {
        "kind": "nonprofit",
        "name": pending.name,
        "summary": "",
        "description": "",
        "country": "US",
        "city": "",
        "website": "",
        "status": "rejected",
        "status_note": "Please add a website.",
        "memberships-TOTAL_FORMS": "0",
        "memberships-INITIAL_FORMS": "0",
        "documents-TOTAL_FORMS": "0",
        "documents-INITIAL_FORMS": "0",
    }
    client.post(reverse("admin:orgs_organization_change", args=[pending.pk]), form)
    assert Organization.objects.get(pk=pending.pk).status_note == "Please add a website."
    assert Organization.objects.get(pk=pending.pk).reviewed_by == boss
