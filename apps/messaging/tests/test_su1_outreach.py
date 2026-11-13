"""SU1: the claim invitation to shortlisted nonprofits with a demand line: off by default, once per nonprofit and per address, capped, never below the floor, one country per instance."""

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone

from apps.messaging import demand, outreach, queue, services
from apps.messaging.models import NonprofitInvite
from apps.nearme.models import SavedSearch
from apps.notify import mail as notify_mail
from apps.notify.models import EmailDay
from apps.orgs.tests.su1_data import entries, page, settings_with

from .conftest import US_NUMBER, publish_address

pytestmark = pytest.mark.django_db
FOOD = ("US", "100000001", "Brooklyn Food Pantry", "Brooklyn, NY")


def on(monkeypatch, **changes):
    settings_with(monkeypatch, **{"enabled": True, "invites_per_day": 25, **changes})


def pantries(n, address=True):
    entries(
        *[("US", f"1000000{i:02d}", f"Brooklyn Food Pantry {i}", "Brooklyn, NY") for i in range(n)]
    )
    if address:
        for i in range(n):
            page("US", f"1000000{i:02d}", "We feed families.", f"pantry{i}@example.com")


def followers(
    django_user_model, n, city="Brooklyn", country="US", cause="food", start=0, stopped=False
):
    for i in range(start, start + n):
        user = django_user_model.objects.create_user(
            f"f{country}{i}{cause}@example.com", city=city, country=country
        )
        SavedSearch.objects.create(
            user=user,
            country=country,
            query=f"cause={cause}",
            stopped_at=timezone.now() if stopped else None,
        )


# --- the switch ------------------------------------------------------------------------------


def test_nothing_sends_while_the_switch_is_off_and_it_ships_off(monkeypatch):
    from apps.orgs import supply  # noqa: PLC0415

    assert supply.settings().enabled is False  # data/supply.json as shipped
    pantries(2)
    assert outreach.invite("US", "100000000") == "off"
    assert outreach.run(["nyc"]) == {"off": 1}
    call_command("invite_supply", metro=["nyc"])
    assert not mail.outbox and not NonprofitInvite.objects.exists()


def test_a_dry_run_sends_and_writes_nothing_even_while_off():
    pantries(3)
    assert outreach.run(["nyc"], dry_run=True) == {"would_send": 3}
    assert not mail.outbox and not NonprofitInvite.objects.exists()


def test_the_command_needs_a_confirmed_metro_or_one_named_by_hand(capsys, monkeypatch):
    on(monkeypatch, launch_metros={"US": (), "IL": ()})
    call_command("invite_supply")
    assert "no launch metro confirmed" in capsys.readouterr().out
    pantries(1)
    call_command("invite_supply", metro=["nyc"])
    assert len(mail.outbox) == 1 and "sent 1" in capsys.readouterr().out
    on(
        monkeypatch, launch_metros={"US": ("nyc", "bos"), "IL": ("tlv", "jer")}
    )  # as the file confirms them
    NonprofitInvite.objects.all().delete()
    call_command("invite_supply", dry_run=True)
    assert "would_send 1" in capsys.readouterr().out


# --- the email -------------------------------------------------------------------------------


def test_each_shortlisted_nonprofit_gets_one_email_at_its_own_public_address(monkeypatch):
    on(monkeypatch)
    pantries(3)
    assert outreach.run(["nyc"]) == {"sent": 3}
    assert outreach.run(["nyc"]) == {"already": 3}  # once, however often it runs
    assert sorted(m.to[0] for m in mail.outbox) == [f"pantry{i}@example.com" for i in range(3)]
    assert all(m.to[0].endswith("@example.com") for m in mail.outbox)
    first = next(m for m in mail.outbox if "Food Pantry 0" in m.subject)
    assert (
        "/removal/" in first.body
        and "only email we send you" in first.body
        and "do not need to reply" in first.body
    )
    assert "/nonprofits/US/100000000/" in first.body
    assert NonprofitInvite.objects.filter(kind="outreach", state="sent").count() == 3


def test_an_address_two_nonprofits_share_is_written_to_once(monkeypatch):
    on(monkeypatch)
    entries(
        ("US", "100000001", "Brooklyn Food Pantry", "Brooklyn, NY"),
        ("US", "100000002", "Brooklyn Food Bank", "Queens, NY"),
    )
    page("US", "100000001", "We feed families.", "same@example.com")
    page(
        "US", "100000002", "We feed families.", "SAME@example.com"
    )  # the same address in another case
    assert outreach.run(["nyc"]) == {"sent": 1, "address_used": 1}
    assert len(mail.outbox) == 1
    key = NonprofitInvite.objects.get().address_key
    assert key and "example.com" not in key  # a keyed hash, never the address


def test_a_nonprofit_with_no_public_address_or_already_claimed_is_not_written_to(monkeypatch):
    on(monkeypatch)
    pantries(1, address=False)
    assert outreach.run(["nyc"]) == {"no_address": 1}
    assert not mail.outbox and not NonprofitInvite.objects.exists()


def test_the_daily_cap_and_the_notices_ceiling_hold_and_a_later_run_continues(monkeypatch):
    on(monkeypatch, invites_per_day=2)
    pantries(4)
    assert outreach.run(["nyc"]) == {"sent": 2, "daily_cap": 1}
    assert len(mail.outbox) == 2
    NonprofitInvite.objects.update(created_at="2020-01-01T00:00:00Z")  # the next day
    EmailDay.objects.update_or_create(
        day=notify_mail.today(), defaults={"sent": notify_mail.limits().emails_per_day}
    )
    assert outreach.run(["nyc"]) == {"already": 2, "over_ceiling": 1}
    assert len(mail.outbox) == 2 and NonprofitInvite.objects.count() == 2  # nothing half written
    EmailDay.objects.all().delete()
    assert outreach.run(["nyc"]) == {"already": 2, "sent": 2}


def test_a_refused_send_loses_nothing_and_is_tried_again(monkeypatch):
    from django.core.mail import EmailMessage  # noqa: PLC0415

    on(monkeypatch)
    pantries(1)
    real = EmailMessage.send
    monkeypatch.setattr(
        EmailMessage, "send", lambda self, *a, **k: (_ for _ in ()).throw(OSError("refused"))
    )
    assert outreach.run(["nyc"]) == {"failed": 1} and not NonprofitInvite.objects.exists()
    monkeypatch.setattr(EmailMessage, "send", real)
    assert outreach.run(["nyc"]) == {"sent": 1}


# --- the demand line -------------------------------------------------------------------------


def test_the_line_names_a_number_only_from_the_floor_and_counts_each_member_once(
    django_user_model, monkeypatch
):
    on(monkeypatch)
    pantries(1)
    followers(django_user_model, 9)
    neutral = demand.line_for("US", "100000000")
    assert "members near you" not in neutral and "9" not in neutral
    followers(django_user_model, 1, start=9)
    assert demand.line_for("US", "100000000") == "10 members near you follow food and hunger."
    SavedSearch.objects.create(
        user=django_user_model.objects.get(email="fus9food@example.com"),
        country="US",
        query="cause=food&near=x",
    )
    assert (
        demand.line_for("US", "100000000") == "10 members near you follow food and hunger."
    )  # one member, two searches
    followers(django_user_model, 10, cause="animals")  # another cause: not counted for a food bank
    assert demand.line_for("US", "100000000").startswith(
        "10 members near you follow food and hunger"
    )


def test_a_stopped_search_another_metro_or_another_country_never_counts(
    django_user_model, monkeypatch
):
    on(monkeypatch)
    pantries(1)
    followers(django_user_model, 9)
    followers(django_user_model, 5, start=20, stopped=True)
    followers(django_user_model, 5, start=40, city="Boston, MA")
    followers(django_user_model, 5, start=60, city="Brooklyn", country="IL")
    assert demand.followers("US") == {("nyc", "food"): 9, ("bos", "food"): 5}
    assert "members near you" not in demand.line_for("US", "100000000")
    assert demand.followers("IL") == {}  # an Israeli member's "Brooklyn" is in no Israeli metro


def test_the_email_carries_the_demand_line_or_a_neutral_one(django_user_model, monkeypatch):
    on(monkeypatch)
    pantries(1)
    outreach.run(["nyc"])
    assert (
        "10 members" not in mail.outbox[0].body
        and "Volunteers use it to find nonprofits" in mail.outbox[0].body
    )
    NonprofitInvite.objects.all().delete()
    followers(django_user_model, 12)
    outreach.run(["nyc"])
    assert "12 members near you follow food and hunger." in mail.outbox[1].body
    assert "example.com" not in mail.outbox[1].body  # no member's address anywhere


# --- the existing invitation (M2) ------------------------------------------------------------


def waiting(ann):
    services.queue_for_nonprofit(ann, "US", US_NUMBER, "Example Food Bank Inc", "Hello", "US")


def test_the_invitation_to_a_nonprofit_someone_wrote_to_is_unchanged_while_off(
    registry, ann, monkeypatch
):
    publish_address()
    waiting(ann)
    assert queue.invite("US", US_NUMBER) == "sent"
    body = mail.outbox[0].body
    assert "members near you" not in body and "Volunteers use it" not in body


def test_the_same_invitation_adds_the_demand_line_once_the_switch_is_on(
    registry, ann, django_user_model, monkeypatch
):
    on(monkeypatch)
    entries(("US", "100000009", "x", "Austin, TX"))  # keep the register shape the fixture uses
    publish_address()
    waiting(ann)
    assert queue.invite("US", US_NUMBER) == "sent"
    body = mail.outbox[0].body
    assert (
        "Volunteers use it to find nonprofits near them that need help." in body
    )  # Austin: no metro, a neutral line


# --- one country per instance ----------------------------------------------------------------


def test_an_instance_of_one_country_never_writes_to_the_other(settings, monkeypatch):
    on(monkeypatch)
    pantries(1)
    settings.BV_COUNTRY = "IL"
    assert outreach.run(["nyc"]) == {"unknown_metro": 1}
    assert outreach.invite("US", "100000000") == "other_country"
    assert not mail.outbox
