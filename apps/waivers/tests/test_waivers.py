"""C14: a day that requires a waiver cannot be joined until the current version is accepted; a new version asks again; the acceptance is in the data export; the switch off changes nothing; other teams and visitors get nothing."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services as accounts
from apps.events import services as events
from apps.events.models import SignUp
from apps.orgs.models import Membership
from apps.orgs.services import RuleError
from apps.waivers import config, rules
from apps.waivers.models import Acceptance, Waiver

from .conftest import make_day


def today():
    return timezone.now().date()


def test_a_required_day_is_refused_until_accepted(waiver_day, volunteer):
    with pytest.raises(RuleError):
        events.join(volunteer, waiver_day)
    rules.accept(volunteer, rules.current(waiver_day.org), "Vera Example", today())
    events.join(volunteer, waiver_day)
    assert SignUp.objects.filter(user=volunteer, event=waiver_day).exists()


def test_a_new_version_asks_again(waiver_day, volunteer, owner):
    rules.accept(volunteer, rules.current(waiver_day.org), "Vera Example", today())
    rules.publish("admin", waiver_day.org, owner, "Waiver 2", "New text.")
    assert rules.current(waiver_day.org).number == 2
    assert not rules.accepted(volunteer, waiver_day)
    old = Waiver.objects.get(org=waiver_day.org, number=1)
    with pytest.raises(RuleError):
        rules.accept(volunteer, old, "Vera Example", today())


def test_name_and_date_are_checked(waiver_day, volunteer):
    waiver = rules.current(waiver_day.org)
    far = today() - timedelta(days=5)
    for name, when in (
        ("V", today()),
        ("", today()),
        ("Vera Example", far),
        ("Vera Example", None),
    ):
        with pytest.raises(RuleError):
            rules.accept(volunteer, waiver, name, when)
    assert not Acceptance.objects.exists()


def test_a_day_without_the_rule_and_the_switch_off_ask_nothing(org, owner, volunteer, monkeypatch):
    day = make_day(org)
    monkeypatch.setattr(config, "enabled", lambda: True)
    rules.publish("owner", org, owner, "W", "Text")
    events.join(volunteer, day)  # no rule on this day
    rules.set_required("owner", owner, day, True)
    events.leave(volunteer, day)
    monkeypatch.setattr(config, "enabled", lambda: False)
    events.join(volunteer, day)  # the switch is off: nothing is asked


def test_only_owners_and_admins_change_the_waiver(org, coordinator, waivers_on):
    with pytest.raises(RuleError):
        rules.publish("coordinator", org, coordinator, "W", "Text")
    with pytest.raises(RuleError):
        rules.publish("owner", org, coordinator, "", "Text")


def test_a_day_cannot_require_a_waiver_that_does_not_exist(org, owner, waivers_on):
    with pytest.raises(RuleError):
        rules.set_required("owner", owner, make_day(org), True)


def test_the_acceptance_is_in_the_data_export(waiver_day, volunteer):
    rules.accept(volunteer, rules.current(waiver_day.org), "Vera Example", today())
    data = accounts.export_data(volunteer)["waivers"]
    assert data[0]["typed_name"] == "Vera Example"
    assert data[0]["version"] == 1
    assert data[0]["text"] == "I take part at my own risk."


def test_the_accept_page_and_the_join_flow(client, waiver_day, volunteer):
    client.force_login(volunteer)
    url = reverse("waivers:accept", kwargs={"pk": waiver_day.pk})
    assert "I take part" in client.get(url).content.decode()
    response = client.post(url, {"full_name": "Vera Example", "typed_date": today().isoformat()})
    assert response.status_code == 302
    assert Acceptance.objects.filter(user=volunteer).count() == 1
    client.post(reverse("events:join", kwargs={"pk": waiver_day.pk}))
    assert SignUp.objects.filter(user=volunteer, event=waiver_day).exists()


def test_a_bad_form_shows_the_error_and_saves_nothing(client, waiver_day, volunteer):
    client.force_login(volunteer)
    url = reverse("waivers:accept", kwargs={"pk": waiver_day.pk})
    response = client.post(url, {"full_name": "V", "typed_date": today().isoformat()})
    assert response.status_code == 200
    assert not Acceptance.objects.exists()


def test_the_join_view_refuses_and_a_visitor_is_sent_to_log_in(client, waiver_day, volunteer):
    client.force_login(volunteer)
    client.post(reverse("events:join", kwargs={"pk": waiver_day.pk}))
    assert not SignUp.objects.exists()
    client.logout()
    assert client.get(reverse("waivers:accept", kwargs={"pk": waiver_day.pk})).status_code == 302


def test_the_pages_are_404_while_the_switch_is_off(client, org, owner, volunteer):
    day = make_day(org)
    client.force_login(owner)
    assert client.get(reverse("waivers:manage", kwargs={"org": org.slug})).status_code == 404
    client.force_login(volunteer)
    assert client.get(reverse("waivers:accept", kwargs={"pk": day.pk})).status_code == 404


def test_the_team_page_publishes_and_toggles(client, org, owner, waivers_on):
    day = make_day(org)
    client.force_login(owner)
    manage = reverse("waivers:manage", kwargs={"org": org.slug})
    assert client.get(manage).status_code == 200
    client.post(manage, {"title": "W", "body": "Text"})
    toggle = reverse("waivers:day", kwargs={"org": org.slug, "event": day.pk})
    client.post(toggle, {"required": "1"})
    assert rules.needed(day) is not None


def test_a_coordinator_only_reads_and_another_team_gets_404(
    client, org, coordinator, rival, waivers_on
):
    client.force_login(coordinator)
    manage = reverse("waivers:manage", kwargs={"org": org.slug})
    assert client.get(manage).status_code == 200
    client.post(manage, {"title": "W", "body": "Text"})
    assert rules.current(org) is None
    client.force_login(Membership.objects.filter(org=rival).first().user)
    assert client.get(manage).status_code == 404
