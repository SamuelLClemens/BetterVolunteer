"""The waiting list of a full day (NP2): a cancelled place fills from the list with no step for the team, in order, and the rules around it."""

import pytest
from django.urls import reverse

from apps.events import services as days
from apps.events.models import Role, SignUp
from apps.notify.models import Notice
from apps.orgs.models import Membership
from apps.orgs.services import RuleError
from apps.volunteers import waiting
from apps.volunteers.kinds import SPOT_OPENED
from apps.volunteers.models import DayWaiter

from .conftest import make_day, make_user, past_day, sign_up, with_settings

pytestmark = pytest.mark.django_db


@pytest.fixture
def full_day(org, volunteer, second_volunteer):
    """A day with one place, taken by Vera; Walt waits for it."""
    day = make_day(org, capacity=1)
    sign_up(volunteer, day)
    assert waiting.wait(second_volunteer, day) == "waiting"
    return day


def test_a_cancelled_place_fills_from_the_waiting_list_with_no_step_for_the_team(
    client, full_day, volunteer, second_volunteer
):
    client.force_login(volunteer)  # Vera taps leave; nobody on the team does anything
    assert client.post(reverse("events:leave", kwargs={"pk": full_day.pk})).status_code == 302
    assert not SignUp.objects.filter(event=full_day, user=volunteer).exists()
    assert SignUp.objects.filter(event=full_day, user=second_volunteer).exists()
    assert not DayWaiter.objects.filter(event=full_day).exists()
    told = Notice.objects.get(user=second_volunteer, kind=SPOT_OPENED)
    assert told.facts["title"] == "Pantry shift"


def test_the_first_in_line_gets_the_place_and_the_rest_keep_their_order(
    org, volunteer, second_volunteer, django_user_model
):
    third, fourth = make_user(django_user_model, "tara"), make_user(django_user_model, "tom")
    day = make_day(org, capacity=1)
    sign_up(volunteer, day)
    for person in (second_volunteer, third, fourth):
        waiting.wait(person, day)
    assert waiting.state(fourth, day)["place"] == 3
    days.leave(volunteer, day)
    assert list(day.signups.values_list("user_id", flat=True)) == [second_volunteer.pk]
    assert waiting.state(third, day)["place"] == 1 and waiting.state(fourth, day)["place"] == 2


def test_more_places_move_the_list_up(org, coordinator, full_day, second_volunteer):
    mine = Membership.objects.get(org=org, user=coordinator)
    days.update(mine, full_day, {"capacity": 2}, [])
    assert SignUp.objects.filter(event=full_day, user=second_volunteer).exists()
    assert not full_day.waiters.exists()


def test_a_day_with_roles_or_a_free_place_has_no_list(org, volunteer, second_volunteer):
    free = make_day(org, capacity=3)
    with pytest.raises(RuleError, match="place free"):
        waiting.wait(volunteer, free)
    roled = make_day(org, capacity=1)
    Role.objects.create(event=roled, name="Driver", spots=1)
    sign_up(second_volunteer, roled)
    with pytest.raises(RuleError, match="roles"):
        waiting.wait(volunteer, roled)


def test_a_finished_or_cancelled_day_is_left_alone(org, volunteer, second_volunteer):
    over = past_day(org, capacity=1)
    sign_up(volunteer, over)
    with pytest.raises(RuleError, match="no longer open"):
        waiting.wait(second_volunteer, over)
    day = make_day(org, capacity=1)
    sign_up(volunteer, day)
    waiting.wait(second_volunteer, day)
    day.status = "cancelled"
    day.save()
    SignUp.objects.filter(event=day).delete()
    assert waiting.fill(day) == 0 and day.waiters.count() == 1


def test_a_person_at_the_sign_up_limit_is_skipped_and_the_next_one_gets_the_place(
    org, volunteer, second_volunteer, django_user_model, monkeypatch
):
    third = make_user(django_user_model, "tara")
    day = make_day(org, capacity=1)
    sign_up(volunteer, day)
    waiting.wait(second_volunteer, day)
    waiting.wait(third, day)
    sign_up(second_volunteer, make_day(org))  # Walt already holds an upcoming day
    monkeypatch.setattr(days, "MAX_UPCOMING_SIGNUPS", 1)
    days.leave(volunteer, day)
    assert list(day.signups.values_list("user_id", flat=True)) == [third.pk]
    assert not day.waiters.exists()


def test_the_list_has_a_cap_and_one_entry_each(
    org, volunteer, second_volunteer, django_user_model, monkeypatch
):
    day = make_day(org, capacity=1)
    sign_up(volunteer, day)
    with_settings(monkeypatch, waiting_max=1)
    waiting.wait(second_volunteer, day)
    assert waiting.wait(second_volunteer, day) == "waiting" and day.waiters.count() == 1
    with pytest.raises(RuleError, match="full"):
        waiting.wait(make_user(django_user_model, "late"), day)


def test_the_day_page_offers_the_list_and_takes_a_person_off_it(
    client, full_day, volunteer, second_volunteer, django_user_model
):
    page = reverse("events:detail", kwargs={"pk": full_day.pk})
    assert "Log in to join the waiting list" in client.get(page).content.decode()
    newcomer = make_user(django_user_model, "tara")
    client.force_login(newcomer)
    assert "Join the waiting list" in client.get(page).content.decode()
    client.post(reverse("volunteers:wait", kwargs={"pk": full_day.pk}))
    shown = client.get(page).content.decode()
    assert "You are number 2 on the waiting list." in shown and "Leave the waiting list" in shown
    client.post(reverse("volunteers:unwait", kwargs={"pk": full_day.pk}))
    assert full_day.waiters.count() == 1  # only Walt is left
    client.force_login(volunteer)
    assert "People are waiting for a place" in client.get(page).content.decode()
