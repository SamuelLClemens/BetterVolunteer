"""Self-reported hours rule tests (G1b): what may be noted, that nothing counts, the invite and sending after the nonprofit joined."""

from datetime import timedelta
from urllib.parse import parse_qs, unquote, urlsplit

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.hours import selfreport, services
from apps.hours.models import HourEntry, SelfReportedHours
from apps.levels import services as levels
from apps.orgs.services import RuleError
from apps.profiles import services as profiles

from .conftest import FOOD_BANK, claim_for, log_hours, member_of, yesterday

pytestmark = pytest.mark.usefixtures("us_registry")


def note(user, minutes=60, when=None, number=FOOD_BANK, description="Sorted cans"):
    return selfreport.report(user, "US", number, when or yesterday(), minutes, description)


def page(name, number=FOOD_BANK):
    return reverse(f"hours:{name}", kwargs={"country": "US", "number": number})


# --- Nothing counts --------------------------------------------------------------------------------


def test_noted_hours_count_toward_no_total_level_or_profile(volunteer):
    note(volunteer, 600)
    assert HourEntry.objects.count() == 0
    totals = services.totals_for_user(volunteer)
    assert not totals["verified"] and not totals["pending"] and not totals["organizations"]
    assert levels.standing(volunteer).minutes == 0
    assert profiles.stats_for(volunteer).is_empty
    assert selfreport.waiting_minutes(volunteer) == 600


# --- The rules -------------------------------------------------------------------------------------


def test_a_claimed_nonprofit_takes_hours_the_ordinary_way(org, volunteer):
    claim_for(org)
    with pytest.raises(RuleError, match="has joined"):
        note(volunteer)


def test_a_waiting_claim_does_not_stop_noting_hours(pending_org, volunteer):
    claim_for(pending_org)
    assert note(volunteer).status == "reported"


def test_a_number_that_is_not_an_active_entry_is_refused(client, volunteer):
    with pytest.raises(RuleError, match="not in the official register"):
        note(volunteer, number="990000099")
    client.force_login(volunteer)
    assert client.get(page("self_report", "990000099")).status_code == 404
    assert client.get(page("self_report", "abc")).status_code == 404


def test_the_integrity_limits_of_ordinary_hours_apply(volunteer):
    with pytest.raises(RuleError, match="days that have started"):
        note(volunteer, when=timezone.now().date() + timedelta(days=5))
    with pytest.raises(RuleError, match="older than"):
        note(volunteer, when=timezone.now().date() - timedelta(days=90))
    with pytest.raises(RuleError, match="at least"):
        note(volunteer, minutes=5)
    with pytest.raises(RuleError, match="at most"):
        note(volunteer, minutes=13 * 60)
    note(volunteer, 60)
    with pytest.raises(RuleError, match="exactly these hours"):
        note(volunteer, 60)


def test_a_day_holds_sixteen_hours_across_ordinary_and_noted_hours(org, volunteer):
    log_hours(volunteer, org, minutes=10 * 60)
    note(volunteer, 5 * 60)
    with pytest.raises(RuleError, match="room for at most"):
        note(volunteer, 2 * 60)


def test_too_many_waiting_notes_are_refused(volunteer):
    for minutes in range(15, 15 * (selfreport.MAX_WAITING_PER_NONPROFIT + 1), 15):
        note(volunteer, minutes, when=yesterday() - timedelta(days=minutes // 15))
    with pytest.raises(RuleError, match="Too many"):
        note(volunteer, 15, when=yesterday() - timedelta(days=30))


# --- The invite ------------------------------------------------------------------------------------


def test_the_invite_offers_the_link_whatsapp_and_a_text_message_and_names_nobody(client, volunteer):
    client.force_login(volunteer)
    response = client.get(page("self_report"))
    invite = response.context["invite"]
    link = response.context["page_url"]
    assert link == f"http://testserver/en/nonprofits/US/{FOOD_BANK}/"
    assert f'value="{link}"' in response.content.decode()
    whatsapp, sms = urlsplit(invite["whatsapp"]), urlsplit(invite["sms"])
    assert (whatsapp.scheme, whatsapp.netloc, whatsapp.path) == ("https", "wa.me", "/")
    assert sms.scheme == "sms" and sms.path == ""
    sent = unquote(parse_qs(whatsapp.query)["text"][0])
    assert sent == invite["text"] == unquote(sms.query.removeprefix("&body="))
    assert "Example Food Bank Inc" in sent and link in sent
    assert volunteer.email not in sent and volunteer.display_name not in sent
    assert (
        "contacts" in response.content.decode()
        and '<input type="file"' not in response.content.decode()
    )


def test_a_waiting_claim_shows_no_invite(client, pending_org, volunteer):
    claim_for(pending_org)
    client.force_login(volunteer)
    response = client.get(page("self_report"))
    assert response.status_code == 200 and response.context["invite"] is None
    assert "A claim is waiting for review" in response.content.decode()


def test_a_claimed_nonprofit_sends_the_volunteer_to_its_page(client, org, volunteer):
    claim_for(org)
    client.force_login(volunteer)
    response = client.get(page("self_report"))
    assert response.status_code == 302 and response["Location"] == org.get_absolute_url()


def test_the_unclaimed_page_offers_the_volunteer_a_way_in(client):
    html = client.get(
        reverse("orgs:listed", kwargs={"country": "US", "number": FOOD_BANK})
    ).content.decode()
    assert (
        f'href="{page("self_report")}"' in html
        and "I volunteered here" in html
        and "I work here" in html
    )


# --- Sending after the nonprofit joined ------------------------------------------------------------


def test_nothing_can_be_sent_before_the_nonprofit_has_joined(client, volunteer):
    row = note(volunteer)
    with pytest.raises(RuleError, match="not joined"):
        selfreport.send(volunteer, row)
    client.force_login(volunteer)
    client.post(reverse("hours:send_noted", kwargs={"pk": row.pk}))
    assert HourEntry.objects.count() == 0 and SelfReportedHours.objects.get().status == "reported"


def test_sending_makes_ordinary_waiting_hours_that_count_only_when_verified(
    client, org, volunteer, coordinator
):
    row = note(volunteer, 120)
    claim_for(org)
    client.force_login(volunteer)
    assert "Send for verification" in client.get(reverse("hours:mine")).content.decode()
    client.post(reverse("hours:send_noted", kwargs={"pk": row.pk}))
    row.refresh_from_db()
    entry = HourEntry.objects.get()
    assert row.status == "sent" and row.entry == entry and entry.status == "pending"
    assert entry.org == org and entry.minutes == 120 and entry.source == "manual"
    assert not services.totals_for_user(volunteer)["verified"]
    assert selfreport.of_user(volunteer) == []
    services.decide(member_of(org, coordinator), entry, "verified")
    assert services.totals_for_user(volunteer)["verified"] == 120
    with pytest.raises(RuleError, match="unsent"):
        selfreport.send(volunteer, row)


def test_the_rules_for_a_claimed_nonprofit_still_apply_when_sending(org, volunteer):
    row = note(volunteer)
    SelfReportedHours.objects.filter(pk=row.pk).update(
        worked_on=timezone.now().date() - timedelta(days=90)
    )
    claim_for(org)
    with pytest.raises(RuleError, match="older than"):
        selfreport.send(volunteer, row)
    assert HourEntry.objects.count() == 0 and SelfReportedHours.objects.get().status == "reported"
