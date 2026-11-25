"""The staff side of Get help: hiding and showing a service keeps the row and its date, a row copied from public sources needs the address of its source, and the lists' keys are checked before a row is saved."""

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.gethelp.models import HelpService

from .conftest import make_service

pytestmark = pytest.mark.django_db
CHANGELIST = "admin:gethelp_helpservice_changelist"


@pytest.fixture
def staff(django_user_model):
    return django_user_model.objects.create_superuser("sol@example.com", password=None)


def test_staff_hide_and_show_services_and_the_date_stays(client, staff, org):
    row = make_service(org)
    before = row.updated_at
    client.force_login(staff)
    for action, hidden in (("hide", True), ("show", False)):
        response = client.post(
            reverse(CHANGELIST), {"action": action, "_selected_action": [row.pk]}, follow=True
        )
        assert response.status_code == 200
        row.refresh_from_db()
        assert row.hidden is hidden and row.updated_at == before


def test_a_member_of_the_public_cannot_open_the_admin_list(client, org, owner):
    make_service(org)
    client.force_login(owner)
    assert client.get(reverse(CHANGELIST)).status_code in (302, 403)


def test_a_row_copied_from_public_sources_needs_its_source_address(org):
    row = HelpService(
        org=org, need="food", name="From the register", summary="Meals.", source="public"
    )
    with pytest.raises(ValidationError) as bad:
        row.full_clean()
    assert "source_url" in bad.value.message_dict
    row.source_url = "https://register.example.org/entry/7"
    row.full_clean()


@pytest.mark.parametrize(
    ("field", "value"),
    [("need", "bogus"), ("languages", ["klingon"]), ("access", ["jetpack"]), ("languages", 7)],
)
def test_the_keys_of_the_lists_are_checked_before_a_row_is_saved(org, field, value):
    row = HelpService(org=org, need="food", name="X", summary="Y")
    setattr(row, field, value)
    with pytest.raises(ValidationError) as bad:
        row.full_clean()
    assert field in bad.value.message_dict


def test_a_cleared_list_box_in_the_admin_means_no_keys(org):
    row = HelpService(org=org, need="food", name="X", summary="Y", languages=None, access=None)
    row.full_clean()
    assert row.languages == [] and row.access == []


def test_the_admin_adds_a_public_source_row_through_its_form(client, staff, org):
    client.force_login(staff)
    add = reverse("admin:gethelp_helpservice_add")
    fields = {
        "org": org.pk,
        "need": "food",
        "name": "From the register",
        "summary": "Hot meals on weekdays.",
        "phone": "(512) 555-0100",
        "source": "public",
        "source_url": "",
    }
    page = client.post(add, fields).content.decode()
    assert "Add the address of the public source." in page and not HelpService.objects.exists()
    fields["source_url"] = "https://register.example.org/entry/7"
    client.post(add, fields)
    row = HelpService.objects.get()
    assert (row.source, row.hidden, row.languages) == ("public", False, [])
