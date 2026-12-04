"""GM1 first steps: a new member sees step one done and the rest waiting; each later step flips on its own record, and the last one reads a verified check-in only."""

import pytest
from django.urls import reverse

from apps.events.models import SignUp
from apps.nearme.models import SavedSearch
from apps.quests import services, steps

from .conftest import TODAY, ago, day_of, hour


def done_keys(user):
    return [step.key for step in steps.first_steps(user) if step.done]


def test_a_new_member_sees_step_one_done_and_four_waiting(volunteer):
    found = steps.first_steps(volunteer)
    assert [step.key for step in found] == [
        "profile",
        "causes",
        "saved_search",
        "first_signup",
        "first_checkin",
    ]
    assert [step.done for step in found] == [True, False, False, False, False]
    journey = services.build(volunteer, "US", TODAY)
    assert (journey.steps_done, journey.steps_total) == (1, 5)
    assert journey.next_step.key == "causes" and not journey.steps_complete


def test_the_quests_page_shows_step_one_done_to_a_new_member(client, volunteer):
    client.force_login(volunteer)
    page = client.get(reverse("quests:index")).content.decode()
    assert "1 of 5 done" in page
    assert page.count("quest-step is-done") == 1
    assert "Join and make your profile" in page and "Choose your causes" in page


def test_choosing_causes_finishes_that_step(client, volunteer):
    client.force_login(volunteer)
    response = client.post(reverse("quests:causes"), {"causes": ["food", "animals"]})
    assert response.status_code == 302
    assert "causes" in done_keys(volunteer)
    client.post(reverse("quests:causes"), {"causes": []})
    assert "causes" not in done_keys(volunteer)


def test_a_saved_search_finishes_that_step(volunteer):
    SavedSearch.objects.create(user=volunteer, country="US", query="cause=food")
    assert "saved_search" in done_keys(volunteer)


def test_a_sign_up_finishes_that_step(volunteer, org):
    SignUp.objects.create(event=day_of(org, "food"), user=volunteer)
    assert "first_signup" in done_keys(volunteer)


@pytest.mark.parametrize("source", ["location", "qr"])
def test_a_verified_check_in_finishes_the_last_step(volunteer, org, source):
    hour(volunteer, org, ago(1), event=day_of(org), source=source)
    assert "first_checkin" in done_keys(volunteer)


def test_verified_hours_logged_by_hand_finish_the_last_step_and_end_the_steps(
    client, volunteer, org
):
    hour(volunteer, org, ago(1), source="manual")
    assert "first_checkin" in done_keys(volunteer)
    assert steps.established(steps.first_steps(volunteer))
    journey = services.build(volunteer, "US", TODAY)
    assert journey.next_step is None and not journey.show_steps
    client.force_login(volunteer)
    for name in ("home:index", "quests:index"):
        assert "First steps" not in client.get(reverse(name)).content.decode()


def test_hand_logged_hours_still_waiting_do_not_end_the_steps(volunteer, org):
    hour(volunteer, org, ago(1), status="pending", source="manual")
    assert not steps.established(steps.first_steps(volunteer))


def test_each_step_has_its_own_button_and_the_check_in_step_follows_the_next_day(
    client, volunteer, org
):
    client.force_login(volunteer)
    page = client.get(reverse("quests:index")).content.decode()
    for label in ("Choose causes", "Save a search", "Find a day", "Open your next day"):
        assert label in page
    assert "Do this step" not in page
    assert steps.first_steps(volunteer)[4].url == reverse("nearme:find")
    day = day_of(org, "food")
    SignUp.objects.create(event=day, user=volunteer)
    assert steps.first_steps(volunteer)[4].url == reverse("events:detail", args=[day.pk])


def test_a_waiting_check_in_does_not_count_yet(volunteer, org):
    hour(volunteer, org, ago(1), status="pending", event=day_of(org), source="location")
    assert "first_checkin" not in done_keys(volunteer)


def test_the_steps_award_nothing(volunteer, org):
    """The first steps are a checklist: all five done moves no stamp, no rhythm month and no level."""
    SavedSearch.objects.create(user=volunteer, country="US", query="cause=food")
    SignUp.objects.create(event=day_of(org), user=volunteer)
    services.save_causes(volunteer, ["food"])
    journey = services.build(volunteer, "US", TODAY)
    assert journey.steps_done == 4
    assert (journey.passport.earned, journey.rhythm.months, journey.level_up) == (0, 0, None)


def test_save_causes_ignores_unknown_ones_and_replaces_the_rest(volunteer):
    services.save_causes(volunteer, ["food", "nonsense", "health"])
    assert services.followed(volunteer) == ("food", "health")
    services.save_causes(volunteer, ["health", "arts"])
    assert services.followed(volunteer) == ("arts", "health")
