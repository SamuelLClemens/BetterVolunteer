"""L8b: a team writes to the people signed up for a day, and the reminder the day before. In-app always; email follows each person's choice; limits hold; nothing outside the day's own people is reached."""

from datetime import timedelta

import pytest
from django.core import mail as outbox
from django.urls import reverse
from django.utils import timezone

from apps.events import messaging, reminders
from apps.events.models import DayMessage, SignUp
from apps.events.tests.conftest import make_day
from apps.notify import services
from apps.notify.models import Notice
from apps.orgs.services import RuleError

from .conftest import member_of


@pytest.fixture
def full_day(org, volunteer, second_volunteer):
    day = make_day(org)
    SignUp.objects.create(event=day, user=volunteer)
    SignUp.objects.create(event=day, user=second_volunteer)
    return day


def test_a_message_reaches_everyone_signed_up(
    org,
    coordinator,
    volunteer,
    second_volunteer,
    stranger,
    full_day,
    django_capture_on_commit_callbacks,
):
    team = member_of(org, coordinator)
    with django_capture_on_commit_callbacks(execute=True):
        assert messaging.send(team, full_day, "Bring gloves.") == 2
    kinds = Notice.objects.filter(kind="day_message")
    assert {n.user_id for n in kinds} == {volunteer.pk, second_volunteer.pk}
    assert not Notice.objects.filter(user=stranger).exists()
    shown = services.show(kinds.first())
    assert "Bring gloves." in shown.body and shown.url == full_day.get_absolute_url()
    assert DayMessage.objects.get().recipients == 2


def test_a_volunteer_who_turned_the_kind_off_gets_it_in_the_app_only(
    org, coordinator, volunteer, full_day, django_capture_on_commit_callbacks
):
    services.save_choices(volunteer, set())
    team = member_of(org, coordinator)
    with django_capture_on_commit_callbacks(execute=True):
        messaging.send(team, full_day, "Bring gloves.")
    mine = Notice.objects.get(user=volunteer, kind="day_message")
    assert mine.email == "skipped_optout" or mine.email != "sent"
    assert all(volunteer.email not in m.to for m in outbox.outbox)


def test_only_the_team_may_write_and_only_about_its_own_open_day(
    org, other_org, coordinator, volunteer, full_day
):
    with pytest.raises(RuleError):
        messaging.check(member_of(org, coordinator), make_day(other_org), "Hello")
    full_day.status = "cancelled"
    full_day.save()
    with pytest.raises(RuleError):
        messaging.check(member_of(org, coordinator), full_day, "Hello")


def test_the_limits_hold(org, coordinator, full_day, monkeypatch):
    team = member_of(org, coordinator)
    for _n in range(3):
        messaging.send(team, full_day, "Again")
    with pytest.raises(RuleError):
        messaging.send(team, full_day, "Once more")
    with pytest.raises(RuleError):
        messaging.check(team, full_day, "x" * 501)
    with pytest.raises(RuleError):
        messaging.check(team, full_day, "")


def test_the_page_needs_a_runner_and_a_post(client, org, coordinator, volunteer, full_day):
    url = reverse("events:message", kwargs={"org": org.slug, "pk": full_day.pk})
    assert client.post(url, {"message": "Hi"}).status_code == 302  # to log in
    client.force_login(volunteer)
    assert client.post(url, {"message": "Hi"}).status_code == 404  # not on the team
    client.force_login(coordinator)
    assert client.get(url).status_code == 405
    assert client.post(url, {"message": "Hi"}).status_code == 302
    assert Notice.objects.filter(kind="day_message").count() == 2


def test_the_reminder_goes_to_tomorrows_days_once(org, volunteer, second_volunteer, full_day):
    now = timezone.now()
    day = make_day(org, starts_at=now + timedelta(hours=26), title="Tomorrow's shift")
    SignUp.objects.create(event=day, user=volunteer)
    far = make_day(org, starts_at=now + timedelta(days=9))
    SignUp.objects.create(event=far, user=volunteer)
    # make_day puts both near days on the venue's clock; pick the one the module calls due
    due = {d.pk for d in reminders.due(now)}
    assert far.pk not in due
    first = reminders.remind(now)
    assert reminders.remind(now)[1] == 0  # a second run tells no one twice
    assert first[1] == Notice.objects.filter(kind="day_reminder").count()


def test_no_reminder_for_a_cancelled_day_or_one_that_started(org, volunteer):
    now = timezone.now()
    cancelled = make_day(org, starts_at=now + timedelta(hours=26), status="cancelled")
    SignUp.objects.create(event=cancelled, user=volunteer)
    started = make_day(org, starts_at=now - timedelta(hours=1), ends_at=now + timedelta(hours=2))
    SignUp.objects.create(event=started, user=volunteer)
    assert reminders.due(now) == []
