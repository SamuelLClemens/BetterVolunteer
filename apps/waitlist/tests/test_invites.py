"""L9 tests: Invite next N takes confirmed addresses by country, city and language within the day's ceiling; the emailed link works for its days and then stops while its row stays; a joined member counts once they have a verified hour."""

from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services as accounts
from apps.accounts.models import Invitation
from apps.hours.tests.conftest import org, owner  # noqa: F401
from apps.notify.models import EmailDay
from apps.waitlist import invites, services
from apps.waitlist.models import Entry

NEXT = "/en/admin/waitlist/entry/invite-next/"


def confirmed(email, country="IL", city="Haifa", language="he", minutes=0):
    return Entry.objects.create(
        email=email,
        door="member",
        country=country,
        city=city,
        language=language,
        consent_version="1",
        consent_at=timezone.now(),
        confirmed_at=timezone.now() + timedelta(minutes=minutes),
    )


@pytest.fixture
def waiting(db):
    return [
        confirmed("ada@example.com", minutes=1),
        confirmed("ben@example.com", "US", "Boston", "en", minutes=2),
        confirmed("cy@example.com", "IL", "Tel Aviv", "he", minutes=3),
        confirmed("di@example.com", "IL", "haifa", "en", minutes=4),
    ]


def link_of(message):
    return next(line for line in message.body.splitlines() if "/waitlist/invited/" in line)


@pytest.mark.django_db
def test_pick_takes_the_oldest_confirmed_and_narrows_by_country_city_language(waiting):
    assert [e.email for e in invites.pick(2)] == ["ada@example.com", "ben@example.com"]
    assert [e.email for e in invites.pick(9, country="US")] == ["ben@example.com"]
    assert [e.email for e in invites.pick(9, city="HAIFA")] == ["ada@example.com", "di@example.com"]
    assert [e.email for e in invites.pick(9, language="he")] == [
        "ada@example.com",
        "cy@example.com",
    ]
    Entry.objects.create(
        email="eve@example.com",
        door="member",
        country="IL",
        language="he",
        consent_version="1",
        consent_at=timezone.now(),
    )  # not confirmed: never picked
    assert "eve@example.com" not in [e.email for e in invites.pick(99)]


@pytest.mark.django_db
def test_invite_next_emails_a_link_and_marks_them_invited(client, staff, waiting):
    client.force_login(staff)
    mail.outbox.clear()
    response = client.post(
        NEXT, {"count": 2, "country": "IL", "city": "", "language": ""}, follow=True
    )
    assert "Invited 2" in response.content.decode()
    assert sorted(m.to[0] for m in mail.outbox) == ["ada@example.com", "cy@example.com"]
    row = Invitation.objects.get(email="ada@example.com")
    assert row.token_hash and row.sent_at and 13 <= (row.expires_at - timezone.now()).days <= 14
    assert Entry.objects.filter(invited_at__isnull=False).count() == 2
    assert "https://" in link_of(mail.outbox[0]) or "http://" in link_of(mail.outbox[0])
    mail.outbox.clear()
    client.post(NEXT, {"count": 5, "country": "", "city": "", "language": ""})
    assert sorted(m.to[0] for m in mail.outbox) == [
        "ben@example.com",
        "di@example.com",
    ]  # nobody twice


@pytest.mark.django_db
def test_the_day_ceiling_stops_the_run_and_the_rest_stay_eligible(client, staff, waiting, ceiling):
    ceiling(1)
    EmailDay.objects.all().delete()
    done = invites.invite_all(invites.pick(3))
    assert done["invited"] == 1 and done["waiting"] == 2
    assert len(invites.pick(9)) == 3


@pytest.mark.django_db
def test_the_link_opens_join_with_the_address_and_an_expired_one_stops_but_stays(client, waiting):
    mail.outbox.clear()
    invites.invite(waiting[0])
    link = link_of(mail.outbox[0]).strip().split("://", 1)[1].split("/", 1)[1]
    response = client.get("/" + link)
    assert response.status_code == 302 and response["Location"] == reverse("accounts:join")
    page = client.get(reverse("accounts:join")).content.decode()
    assert 'value="ada@example.com"' in page
    assert accounts.may_join("ada@example.com")
    Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert client.get("/" + link).status_code == 410
    assert not accounts.may_join("ada@example.com")
    assert Invitation.objects.filter(email="ada@example.com").exists()
    assert invites.pick(1)[0].email == "ada@example.com"  # invited again at the next run
    assert client.get("/en/waitlist/invited/not-a-token/").status_code == 410


@pytest.mark.django_db
def test_joining_marks_the_invitation_used(waiting, django_user_model):
    invites.invite(waiting[0])
    django_user_model.objects.create_user("ada@example.com")
    assert Invitation.objects.get(email="ada@example.com").claimed_at is not None
    assert Entry.objects.get(email="ada@example.com").joined_at is not None
    assert services.counts()["joined"] == 1 and services.counts()["joined_verified"] == 0
