"""Staff tests: only staff see the list, the filters and counts work, Invite selected adds confirmed addresses to the invitation list (and an invited address can then join), and Send the waiting confirmations respects the day's ceiling."""

import pytest
from django.core import mail

from apps.accounts import services as accounts
from apps.accounts.models import Invitation
from apps.accounts.tests.conftest import BORN
from apps.notify.models import EmailDay
from apps.waitlist.models import Entry

from .conftest import sign_up

LIST = "/en/admin/waitlist/entry/"


def act(client, action, entries):
    return client.post(
        LIST, {"action": action, "_selected_action": [e.pk for e in entries]}, follow=True
    )


@pytest.fixture
def people(client, django_user_model):
    """Four synthetic entries: Ada (confirmed volunteer, Israel), Ben (confirmed business, US), Cy (email sent only) and Di (unconfirmed, over the ceiling)."""
    sign_up(client, "ada@example.com", door="member", country="IL", city="Haifa", language="he")
    sign_up(client, "ben@example.com", door="business", country="US", city="Boston", language="en")
    sign_up(client, "cy@example.com", door="nonprofit", country="other", city="", language="en")
    Entry.objects.filter(email__in=["ada@example.com", "ben@example.com"]).update(
        confirmed_at="2026-11-01T10:00:00Z"
    )
    Entry.objects.create(
        email="di@example.com",
        door="member",
        country="IL",
        language="he",
        consent_version="1",
        consent_at="2026-11-01T10:00:00Z",
    )
    return {e.email.split("@")[0]: e for e in Entry.objects.all()}


@pytest.mark.django_db
def test_a_visitor_and_a_member_never_see_the_list(client, member):
    assert client.get(LIST).status_code == 302
    client.force_login(member)
    assert client.get(LIST).status_code == 302


@pytest.mark.django_db
def test_staff_see_the_counts_and_cannot_add_an_entry(client, staff, people):
    client.force_login(staff)
    html = client.get(LIST).content.decode()
    assert "<strong>4</strong> entries" in html and "<strong>2</strong> confirmed" in html
    assert "<strong>1</strong> email not sent yet" in html and "ada@example.com" in html
    assert client.get(LIST + "add/").status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("query", "shown"),
    [
        ("door__exact=business", {"ben"}),
        ("country__exact=IL", {"ada", "di"}),
        ("language__exact=he", {"ada", "di"}),
        ("city=Boston", {"ben"}),
        ("status=confirmed", {"ada", "ben"}),
        ("status=waiting", {"cy"}),
        ("status=not_sent", {"di"}),
    ],
)
def test_the_filters_narrow_the_list(client, staff, people, query, shown):
    client.force_login(staff)
    page = client.get(f"{LIST}?{query}").content.decode()
    assert {name for name in people if f"{name}@example.com" in page} == shown


@pytest.mark.django_db
def test_invite_selected_invites_only_confirmed_addresses_and_is_safe_to_repeat(
    client, staff, people
):
    client.force_login(staff)
    mail.outbox.clear()
    response = act(client, "invite_selected", people.values())
    text = response.content.decode()
    assert "Invited 2." in text and "not confirmed yet" in text and len(mail.outbox) == 2
    assert set(Invitation.objects.values_list("email", flat=True)) == {
        "ada@example.com",
        "ben@example.com",
    }
    assert Invitation.objects.get(email="ada@example.com").note == "Waiting list: Volunteer, IL"
    mail.outbox.clear()
    assert Entry.objects.filter(invited_at__isnull=False).count() == 2
    again = act(client, "invite_selected", people.values()).content.decode()
    assert "Invited 0." in again and "already invited" in again and Invitation.objects.count() == 2
    assert not mail.outbox


@pytest.mark.django_db
def test_an_invited_address_can_join(client, staff, people, code_sent):
    assert not accounts.may_join("ada@example.com")
    client.force_login(staff)
    act(client, "invite_selected", [people["ada"]])
    client.logout()
    assert accounts.may_join("ada@example.com")
    mail.outbox.clear()
    client.post(
        "/en/join/", {"email": "ada@example.com", "door": "member", "confirm_age": "on", **BORN}
    )
    assert code_sent()


@pytest.mark.django_db
def test_invite_selected_skips_an_address_that_already_has_an_account(
    client, staff, people, django_user_model
):
    django_user_model.objects.create_user("ada@example.com")
    client.force_login(staff)
    assert "Skipped 1" in act(client, "invite_selected", [people["ada"]]).content.decode()
    assert not Invitation.objects.exists()


@pytest.mark.django_db
def test_the_send_action_sends_waiting_confirmations_within_the_ceiling(
    client, staff, people, ceiling
):
    ceiling(1)
    EmailDay.objects.all().delete()
    mail.outbox.clear()
    client.force_login(staff)
    text = act(client, "send_confirmations", people.values()).content.decode()
    assert "Sent 1 confirmation" in text and len(mail.outbox) == 1
    assert mail.outbox[0].to == ["di@example.com"]
