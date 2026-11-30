"""The table screen (P2): team check-in and check-out, assisted members, the `.invalid` mail guard, the kiosk lock."""

from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.accounts import assisted
from apps.accounts.models import AssistedMember
from apps.checkin import team
from apps.checkin.models import CheckIn
from apps.checkin.tests.conftest import running_day_for
from apps.core import paper
from apps.hours.models import HourAudit, HourEntry
from apps.hours.services import RuleError
from apps.levels import printcard, services

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setattr(
        paper,
        "settings",
        lambda: paper.Settings(
            card_print_enabled=True, team_scan_enabled=True, assisted_enabled=True
        ),
    )


def member(org, user):
    return org.memberships.get(user=user)


def url(org, day, name="checkin:kiosk"):
    return reverse(name, kwargs={"org": org.slug, "pk": day.pk})


def test_team_check_in_and_out_makes_hours_verified_by_the_team_member(org, coordinator, volunteer):
    day = running_day_for(org, volunteer)
    actor = member(org, coordinator)
    team.check_in(actor, day, volunteer, timezone.now() - timedelta(hours=1))
    row = team.check_out(actor, day, volunteer)
    assert (
        row.outcome == "verified" and row.in_method == "team" and row.checked_in_by == coordinator
    )
    entry = row.entry
    assert entry.status == "verified" and entry.source == "team" and entry.auto_rule == ""
    assert entry.decided_by == coordinator
    audit = HourAudit.objects.filter(entry=entry, action="verified").get()
    assert audit.actor == coordinator and "team" in audit.note


def test_nobody_scans_themselves_or_another_orgs_day(org, other_org, coordinator, volunteer):
    day = running_day_for(org, coordinator)
    with pytest.raises(RuleError):
        team.check_in(member(org, coordinator), day, coordinator)
    day2 = running_day_for(org, volunteer)
    outsider = other_org.memberships.first()
    with pytest.raises(RuleError):
        team.check_in(outsider, day2, volunteer)


def test_a_plain_volunteer_member_cannot_decide(org, volunteer, second_volunteer):
    day = running_day_for(org, second_volunteer)
    plain = org.memberships.create(user=volunteer, role="member")
    with pytest.raises(RuleError):
        team.check_in(plain, day, second_volunteer)


def test_the_card_number_or_scan_names_the_person(volunteer):
    card = services.card_for(volunteer)
    assert team.volunteer_for(card.number) == volunteer
    assert team.volunteer_for(printcard.make_token(card)) == volunteer
    with pytest.raises(RuleError):
        team.volunteer_for("nonsense")


def test_the_address_a_camera_reads_from_the_card_names_the_person(volunteer):
    """The card's QR holds an address, and the table screen's camera fills it in as read."""
    card = services.card_for(volunteer)
    link = reverse("card_print_check", args=[printcard.make_token(card)])
    for scanned in (
        f"https://example.org{link}",
        f"http://localhost:8771{link}?x=1#top",
        f"  https://example.org{link}/  ",
        link,
    ):
        assert team.volunteer_for(scanned) == volunteer


def test_an_address_with_a_forged_or_replaced_card_is_not_accepted(volunteer):
    card = services.card_for(volunteer)
    token = printcard.make_token(card)
    with pytest.raises(RuleError):
        team.volunteer_for(f"https://example.org/p/{token}x")
    with pytest.raises(RuleError):
        team.volunteer_for("https://example.org/p/")
    with pytest.raises(RuleError):
        team.volunteer_for("https://example.org/p/" + "a" * 400)


def test_the_switch_off_refuses(monkeypatch, org, coordinator, volunteer):
    monkeypatch.setattr(paper, "settings", lambda: paper.Settings())
    day = running_day_for(org, volunteer)
    with pytest.raises(RuleError):
        team.check_in(member(org, coordinator), day, volunteer)


def test_screen_lists_names_only_and_has_no_address(client, org, coordinator, volunteer):
    volunteer.display_name = "Vera Voss"
    volunteer.save()
    day = running_day_for(org, volunteer)
    client.force_login(coordinator)
    page = client.get(url(org, day))
    html = page.content.decode()
    assert page.status_code == 200 and "Vera Voss" in html and "@" not in html
    assert page["Permissions-Policy"].startswith("camera=(self)")


def test_screen_posts_check_in_and_out(client, org, coordinator, volunteer):
    day = running_day_for(org, volunteer)
    client.force_login(coordinator)
    signup = day.signups.get()
    client.post(url(org, day), {"action": "in", "signup": signup.pk})
    assert CheckIn.objects.get(event=day, user=volunteer).is_open
    client.post(url(org, day), {"action": "out", "signup": signup.pk})
    assert not CheckIn.objects.get(event=day, user=volunteer).is_open


def test_screen_is_hidden_from_others_and_when_off(client, monkeypatch, org, volunteer, stranger):
    day = running_day_for(org, volunteer)
    assert client.get(url(org, day)).status_code in (302, 404)
    client.force_login(stranger)
    assert client.get(url(org, day)).status_code == 404
    monkeypatch.setattr(paper, "settings", lambda: paper.Settings())
    client.force_login(org.memberships.first().user)
    assert client.get(url(org, day)).status_code == 404


def test_assisted_member_has_no_real_address_and_needs_consent(client, org, coordinator, volunteer):
    day = running_day_for(org, volunteer)
    client.force_login(coordinator)
    client.post(url(org, day), {"action": "add", "name": "Sam"})
    assert not AssistedMember.objects.exists()
    client.post(url(org, day), {"action": "add", "name": "Sam", "consent": "yes"})
    made = AssistedMember.objects.get()
    assert made.user.email.endswith(".invalid") and not made.user.has_usable_password()
    assert made.created_by == coordinator and made.consent_version == assisted.CONSENT_VERSION
    assert day.signups.filter(user=made.user).exists()
    assert CheckIn.objects.get(user=made.user).is_open


def test_no_mail_leaves_for_an_invalid_address(settings):
    from django.core.mail import EmailMessage, send_mail

    mail.outbox.clear()
    send_mail("Hi", "Body", "from@example.com", ["x@assisted.bettervolunteer.invalid"])
    EmailMessage("Hi", "Body", "from@example.com", ["y@a.invalid"], cc=["z@b.invalid"]).send()
    assert mail.outbox == []
    send_mail("Hi", "Body", "from@example.com", ["a@example.com", "b@c.invalid"])
    assert [m.to for m in mail.outbox] == [["a@example.com"]]


def test_sign_in_mail_for_an_assisted_address_is_not_sent(client, org, coordinator, volunteer):
    day = running_day_for(org, volunteer)
    user = assisted.create(member(org, coordinator), day, "Sam")
    mail.outbox.clear()
    from allauth.account.adapter import get_adapter

    get_adapter().send_mail("account/email/login_code", user.email, {"code": "123456"})
    assert mail.outbox == []


def test_a_table_screen_session_is_signed_out_anywhere_else(client, org, coordinator, volunteer):
    day = running_day_for(org, volunteer)
    client.force_login(coordinator)
    client.get(url(org, day))
    page = client.get(reverse("core:home") if False else "/en/")
    assert page.status_code == 302 and "login" in page["Location"]
    assert "_auth_user_id" not in client.session


def test_leaving_the_table_screen_keeps_the_sign_in(client, org, coordinator, volunteer):
    day = running_day_for(org, volunteer)
    client.force_login(coordinator)
    client.get(url(org, day))
    client.post(url(org, day, "checkin:kiosk_leave"))
    assert "login" not in client.get("/en/")["Location"]
    assert "_auth_user_id" in client.session


def test_hours_entered_twice_are_refused(org, coordinator, volunteer):
    day = running_day_for(org, volunteer)
    actor = member(org, coordinator)
    team.check_in(actor, day, volunteer, timezone.now() - timedelta(hours=1))
    team.check_out(actor, day, volunteer)
    assert HourEntry.objects.filter(user=volunteer, event=day).count() == 1
    with pytest.raises(RuleError):
        team.check_in(actor, day, volunteer)
