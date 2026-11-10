"""The nonprofit door ahead of volunteers (L8a): `BV_NONPROFIT_OPEN` is off unless set, opens only the nonprofit door, and never approves a registration."""

import pytest
from django.conf import settings
from django.core import mail
from django.test import Client, override_settings

from apps.accounts import services
from apps.accounts.models import User
from apps.orgs.models import Organization

from .test_join import JOIN, join

NEW = "stranger@example.com"


def test_the_switch_is_off_in_the_shipped_settings():
    assert settings.NONPROFIT_OPEN is False and settings.INVITE_ONLY is True


@pytest.mark.django_db
@pytest.mark.parametrize("door", ["nonprofit", "business", "member"])
def test_with_the_switch_off_no_door_opens_to_an_uninvited_address(client, door):
    response = join(client, NEW, door=door)
    assert response.status_code == 200 and "open by invitation" in response.content.decode()
    assert not User.objects.filter(email=NEW).exists() and mail.outbox == []


@pytest.mark.django_db
@override_settings(NONPROFIT_OPEN=True)
def test_with_the_switch_on_the_nonprofit_door_takes_an_uninvited_address(client):
    response = join(client, NEW, door="nonprofit")
    assert response.status_code == 302
    assert User.objects.get(email=NEW).start == "nonprofit"
    assert len(mail.outbox) == 1  # the emailed code that confirms the address


@pytest.mark.django_db
@override_settings(NONPROFIT_OPEN=True)
@pytest.mark.parametrize("door", ["member", "business"])
def test_with_the_switch_on_the_other_doors_stay_by_invitation(client, door):
    response = join(client, NEW, door=door)
    assert response.status_code == 200 and "open by invitation" in response.content.decode()
    assert not User.objects.filter(email=NEW).exists()


@pytest.mark.django_db
@override_settings(NONPROFIT_OPEN=True)
def test_an_unknown_door_is_a_volunteer_not_a_nonprofit(client):
    response = join(client, NEW, door="admin")
    assert response.status_code == 200 and not User.objects.filter(email=NEW).exists()


@pytest.mark.django_db
@override_settings(NONPROFIT_OPEN=True)
def test_the_join_page_of_the_nonprofit_door_drops_the_pilot_note_and_the_others_keep_it(client):
    door = client.get(f"{JOIN}?as=nonprofit").content.decode()
    assert "open by invitation" not in door and "Request an invitation" not in door
    assert "register your nonprofit" in door
    for other in ("member", "business"):
        assert "open by invitation" in client.get(f"{JOIN}?as={other}").content.decode()


@pytest.mark.django_db
@override_settings(NONPROFIT_OPEN=True)
def test_the_passkey_sign_up_of_the_nonprofit_door_drops_the_note_too(client):
    html = client.get("/en/accounts/signup/passkey/?as=nonprofit").content.decode()
    assert "open by invitation" not in html
    assert "open by invitation" in client.get("/en/accounts/signup/passkey/").content.decode()


@pytest.mark.django_db
@override_settings(NONPROFIT_OPEN=True)
def test_an_account_made_at_the_nonprofit_door_still_has_no_page_until_staff_approve(
    client, django_user_model
):
    join(client, NEW, door="nonprofit")
    user = User.objects.get(email=NEW)
    client.force_login(user)
    details = {
        "kind": "nonprofit", "name": "Door Test Shelter", "summary": "", "description": "",
        "country": "US", "city": "Austin", "website": "", "identifier": "",
    }  # fmt: skip
    assert client.post("/en/o/new/", details).status_code == 302
    org = Organization.objects.get(name="Door Test Shelter")
    assert org.status == "pending"
    assert Client().get(f"/en/o/{org.slug}/").status_code == 404  # a stranger finds no page


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("invite_only", "nonprofit_open", "door", "joins"),
    [
        (True, False, "nonprofit", False),
        (True, True, "nonprofit", True),
        (True, True, "member", False),
        (True, True, "business", False),
        (False, False, "member", True),
        (False, False, "nonprofit", True),
    ],
)
def test_who_may_join(invite_only, nonprofit_open, door, joins):
    with override_settings(INVITE_ONLY=invite_only, NONPROFIT_OPEN=nonprofit_open):
        assert services.may_join(NEW, door) is joins


@pytest.mark.django_db
def test_an_invited_address_joins_at_any_door_with_the_switch_off():
    from apps.accounts.models import Invitation

    Invitation.objects.create(email=NEW)
    assert all(services.may_join(NEW, door) for door in ("member", "nonprofit", "business"))
