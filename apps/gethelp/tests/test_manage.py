"""A nonprofit team's pages for its services: who may open and change what (the whole team reads, owners and admins change), each field's error beside the field, one service at a time, and that a switch that is off, a business or a stranger gets nothing."""

import pytest
from django.urls import reverse

from apps.gethelp.models import HelpService

from .conftest import make_service

pytestmark = pytest.mark.django_db
FORM = {
    "need": "food",
    "name": "Weekly food pantry",
    "summary": "Groceries for neighbours.",
    "phone": "5125550100",
}


def url(name, nonprofit, **kwargs):
    return reverse(f"gethelp:{name}", kwargs={"org": nonprofit.slug, **kwargs})


@pytest.fixture(autouse=True)
def on(help_switch):
    help_switch(services_enabled=True)


def test_the_pages_answer_404_while_the_switch_is_off(client, org, owner, help_switch):
    help_switch(services_enabled=False)
    client.force_login(owner)
    assert client.get(url("manage", org)).status_code == 404
    assert client.get(url("new", org)).status_code == 404


def test_a_business_a_stranger_and_a_signed_out_visitor_get_nothing(
    client, org, other_org, stranger, owner
):
    client.force_login(stranger)  # Stan owns the business and is not on the nonprofit's team
    assert client.get(url("manage", other_org)).status_code == 404  # a business
    assert client.get(url("manage", org)).status_code == 404
    assert client.get(url("new", org)).status_code == 404
    assert client.post(url("new", org), FORM).status_code == 404
    client.logout()
    response = client.get(url("manage", org))
    assert response.status_code == 302 and "/login/" in response["Location"]
    assert not HelpService.objects.exists()


@pytest.mark.parametrize(
    ("who", "changes"),
    [("owner", True), ("admin_user", True), ("coordinator", False), ("staff_user", False)],
)
def test_the_whole_team_reads_the_list_and_only_owners_and_admins_get_the_buttons(
    client, org, request, who, changes
):
    make_service(org)
    client.force_login(request.getfixturevalue(who))
    page = client.get(url("manage", org)).content.decode()
    assert "Weekly food pantry" in page
    assert ("List a service" in page) is changes
    assert ("Remove" in page) is changes
    assert ("Only owners and admins can change the services." in page) is not changes


@pytest.mark.parametrize("who", ["coordinator", "staff_user"])
def test_coordinators_and_staff_cannot_open_the_form_or_change_anything(client, org, request, who):
    row = make_service(org)
    client.force_login(request.getfixturevalue(who))
    assert client.get(url("new", org)).status_code == 403
    assert client.post(url("new", org), {**FORM, "name": "Another"}).status_code == 403
    assert client.get(url("edit", org, pk=row.pk)).status_code == 403
    assert client.post(url("edit", org, pk=row.pk), {**FORM, "name": "Changed"}).status_code == 403
    assert client.post(url("remove", org, pk=row.pk)).status_code == 403
    assert list(HelpService.objects.values_list("name", flat=True)) == ["Weekly food pantry"]


def test_an_owner_lists_a_service_and_lands_back_on_the_list(client, org, owner):
    client.force_login(owner)
    response = client.post(
        url("new", org), {**FORM, "languages": ["en"], "access": ["wheelchair"]}, follow=True
    )
    assert response.redirect_chain == [(url("manage", org), 302)]
    page = response.content.decode()
    assert "Your service is saved." in page and "Weekly food pantry" in page
    row = HelpService.objects.get()
    assert (row.org, row.phone, row.languages, row.access) == (
        org,
        "(512) 555-0100",
        ["en"],
        ["wheelchair"],
    )


def test_a_wrong_form_shows_each_error_beside_its_field_and_saves_nothing(client, org, owner):
    client.force_login(owner)
    page = client.post(
        url("new", org), {"need": "", "name": "", "summary": "", "phone": "12"}
    ).content.decode()
    for message in (
        "Choose what the service helps with.",
        "Give the service a name.",
        "Say what the service offers.",
        "Write a full phone number, with the area code.",
    ):
        assert message in page
    assert 'class="errorlist"' in page and not HelpService.objects.exists()


def test_a_form_with_no_way_to_reach_the_nonprofit_says_so(client, org, owner):
    client.force_login(owner)
    page = client.post(url("new", org), {**FORM, "phone": ""}).content.decode()
    assert "Add at least one way to reach you" in page and not HelpService.objects.exists()


def test_a_name_already_listed_is_refused_beside_the_name(client, org, owner):
    make_service(org)
    client.force_login(owner)
    page = client.post(url("new", org), {**FORM, "name": "weekly FOOD pantry"}).content.decode()
    assert "You already list a service with this name." in page
    assert HelpService.objects.count() == 1


def test_the_form_starts_with_the_saved_values_and_saving_changes_the_row(client, org, admin_user):
    row = make_service(org, eligibility="Anyone.", languages=["es"])
    client.force_login(admin_user)
    page = client.get(url("edit", org, pk=row.pk)).content.decode()
    assert 'value="Weekly food pantry"' in page and "Anyone." in page and "checked" in page
    before = row.updated_at
    response = client.post(
        url("edit", org, pk=row.pk), {**FORM, "summary": "Changed words."}, follow=True
    )
    assert response.status_code == 200 and "Your service is saved." in response.content.decode()
    row.refresh_from_db()
    assert row.summary == "Changed words." and row.updated_at > before


def test_another_nonprofits_service_cannot_be_opened_changed_or_removed(
    client, org, owner, nonprofit_in
):
    theirs = make_service(nonprofit_in("Second Pantry", "Austin"))
    client.force_login(owner)
    assert client.get(url("edit", org, pk=theirs.pk)).status_code == 404
    assert client.post(url("edit", org, pk=theirs.pk), FORM).status_code == 404
    page = client.post(url("remove", org, pk=theirs.pk), follow=True).content.decode()
    assert "That service is not on your list." in page
    assert HelpService.objects.filter(pk=theirs.pk).exists()


def test_removing_needs_a_post_and_takes_the_service_off_the_list(client, org, owner):
    row = make_service(org)
    client.force_login(owner)
    assert client.get(url("remove", org, pk=row.pk)).status_code == 405
    page = client.post(url("remove", org, pk=row.pk), follow=True).content.decode()
    assert "The service was removed." in page and not HelpService.objects.exists()


def test_a_nonprofit_that_waits_for_approval_reads_the_page_but_lists_nothing(client, org, owner):
    org.status = "pending"
    org.save()
    client.force_login(owner)
    page = client.get(url("manage", org)).content.decode()
    assert "once your nonprofit is approved" in page and "List a service" not in page
    refused = client.post(url("new", org), FORM).content.decode()
    assert "once your nonprofit is approved" in refused and not HelpService.objects.exists()


def test_the_limit_is_stated_and_enforced(client, org, owner, help_switch):
    help_switch(max_services=1)
    make_service(org)
    client.force_login(owner)
    assert "up to 1 services" in client.get(url("manage", org)).content.decode()
    page = client.post(url("new", org), {**FORM, "name": "A second one"}).content.decode()
    assert "You can list up to 1 services." in page and HelpService.objects.count() == 1


def test_the_team_sees_a_row_staff_hid_or_copied_marked_as_such(client, org, owner):
    make_service(org, name="Hidden one", hidden=True)
    make_service(
        org, name="Copied one", source="public", source_url="https://register.example.org/entry/7"
    )
    client.force_login(owner)
    page = client.get(url("manage", org)).content.decode()
    assert "Staff hid it: the public does not see it." in page
    assert "Staff copied this from your public sources." in page
