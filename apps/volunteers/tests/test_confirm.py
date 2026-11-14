"""The no-show tools (NP2): the confirmation two days before a day, once, and the one-tap "I cannot come" page that frees the place for the waiting list."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events.models import SignUp
from apps.notify import services as notices
from apps.notify.models import Notice
from apps.volunteers import confirm, tokens, waiting
from apps.volunteers.kinds import DAY_CONFIRM

from .conftest import make_day, sign_up

pytestmark = pytest.mark.django_db


def cannot_url(day, token):
    return reverse("volunteers:cannot", kwargs={"pk": day.pk, "token": token})


def test_the_confirmation_is_made_once_for_a_day_two_days_ahead(org, volunteer):
    now = timezone.now()
    ahead = make_day(org, timezone="UTC", starts_at=now + timedelta(days=2))
    tomorrow = make_day(org, timezone="UTC", starts_at=now + timedelta(days=1))
    later = make_day(org, timezone="UTC", starts_at=now + timedelta(days=4))
    for day in (ahead, tomorrow, later):
        sign_up(volunteer, day)
    assert confirm.send(now) == (1, 1)
    assert confirm.send(now) == (1, 0)  # a second run, or a late one, asks no one twice
    shown = notices.show(Notice.objects.get(user=volunteer, kind=DAY_CONFIRM))
    assert shown.url.startswith(f"/en/opportunities/{ahead.pk}/cannot-come/")
    assert "Still coming?" in shown.title and "need do nothing" in shown.body


def test_the_one_tap_page_frees_the_place_and_the_list_moves_up(
    client, org, volunteer, second_volunteer
):
    day = make_day(org, capacity=1)
    sign_up(volunteer, day)
    waiting.wait(second_volunteer, day)
    url = cannot_url(day, tokens.make(volunteer.pk, day.pk))
    page = client.get(url)  # no sign-in; a GET only shows the page
    assert "I cannot come" in page.content.decode()
    assert SignUp.objects.filter(user=volunteer, event=day).exists()
    done = client.post(url)
    assert "Your place is free" in done.content.decode()
    assert SignUp.objects.filter(user=second_volunteer, event=day).exists()
    assert (
        "You are not signed up" in client.get(url).content.decode()
    )  # the second tap changes nothing


def test_a_wrong_changed_or_old_link_changes_nothing(client, org, volunteer, monkeypatch):
    day, other = make_day(org), make_day(org)
    sign_up(volunteer, day)
    for token in (
        "junk",
        tokens.make(volunteer.pk, other.pk),
        tokens.make(volunteer.pk + 99, day.pk),
    ):
        assert "does not work" in client.post(cannot_url(day, token)).content.decode()
    monkeypatch.setattr(tokens, "MAX_AGE", -1)  # every link is old
    assert (
        "does not work"
        in client.post(cannot_url(day, tokens.make(volunteer.pk, day.pk))).content.decode()
    )
    assert SignUp.objects.filter(user=volunteer, event=day).exists()


def test_a_day_that_has_started_cannot_be_left_this_way(client, org, volunteer):
    now = timezone.now()
    day = make_day(org, starts_at=now - timedelta(hours=1), ends_at=now + timedelta(hours=2))
    sign_up(volunteer, day)
    done = client.post(cannot_url(day, tokens.make(volunteer.pk, day.pk)))
    assert "has started" in done.content.decode()
    assert SignUp.objects.filter(user=volunteer, event=day).exists()
