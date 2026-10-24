"""Level rules: the level comes from verified hours only and rises with them, the card number is random, and a card token is valid, expired or rejected."""

from datetime import timedelta

import pytest
from django.core import signing
from django.utils import timezone

from apps.accounts import services as accounts
from apps.levels import services
from apps.levels.models import Card

from .conftest import give_hours


def test_a_member_with_no_hours_is_a_better_volunteer_with_the_way_to_level_one(volunteer):
    standing = services.standing(volunteer)
    assert standing.level.number == 0 and standing.level.display_name == "Better Volunteer"
    assert standing.next_level.number == 1 and standing.next_level.fruit == "Apple"
    assert standing.minutes == 0 and standing.minutes_to_next == 480 and standing.percent == 0


def test_the_level_rises_as_verified_hours_are_added(volunteer, org):
    give_hours(volunteer, org, 7)
    assert services.standing(volunteer).level.number == 0  # a day is 8 hours
    give_hours(volunteer, org, 1)
    assert services.standing(volunteer).level.number == 1
    give_hours(volunteer, org, 10)
    assert services.standing(volunteer).level.number == 2
    give_hours(volunteer, org, 70)
    assert services.standing(volunteer).level.number == 6


def test_only_verified_hours_count(volunteer, org):
    give_hours(volunteer, org, 40, status="pending")
    give_hours(volunteer, org, 40, status="declined")
    give_hours(volunteer, org, 40, status="withdrawn")
    assert services.standing(volunteer).level.number == 0


def test_hours_verified_by_a_check_in_rule_count_like_any_verified_hours(volunteer, org):
    give_hours(
        volunteer, org, 8, auto_rule="geofence"
    )  # C7: verified at once, no person decided it
    assert services.standing(volunteer).level.number == 1


def test_one_persons_hours_never_lift_anothers_level(volunteer, stranger, org):
    give_hours(volunteer, org, 100)
    assert services.standing(volunteer).level.number == 6
    assert services.standing(stranger).level.number == 0


def test_progress_is_the_share_of_the_way_to_the_next_level(volunteer, org):
    give_hours(volunteer, org, 24)  # level 2 starts at 18 h and level 3 at 30 h
    standing = services.standing(volunteer)
    assert (standing.level.number, standing.minutes_to_next, standing.percent) == (2, 360, 50)


def test_the_top_level_has_no_next_step():
    standing = services.standing_for(2500 * 60)
    assert standing.level.number == 30 and standing.next_level is None
    assert standing.minutes_to_next == 0 and standing.percent == 100


def test_a_visitor_has_every_level_locked():
    ladder = services.steps(None)
    assert len(ladder) == 30 and all(step.locked for step in ladder)


def test_a_member_has_lower_levels_unlocked_their_own_current_and_higher_ones_locked():
    ladder = services.steps(services.standing_for(72 * 60))
    states = [step.state for step in ladder]
    assert states[:4] == ["unlocked"] * 4 and states[4] == "current"
    assert states[5:] == ["locked"] * 25


def test_a_member_before_the_first_fruit_has_every_level_locked_and_none_current():
    ladder = services.steps(services.standing_for(7 * 60 + 59))
    assert len(ladder) == 30 and all(step.locked for step in ladder)


def test_the_card_number_is_random_stable_and_not_the_database_id(volunteer, stranger):
    card = services.card_for(volunteer)
    assert services.card_for(volunteer) == card and Card.objects.count() == 1
    assert len(card.number) == 12 and set(card.number) <= set(services.CARD_ALPHABET)
    assert card.number != str(card.pk) and card.number != services.card_for(stranger).number
    assert services.display_number(card).count("-") == 2


def test_the_first_name_is_never_an_email_address(django_user_model):
    named = django_user_model.objects.create_user("a@example.com", display_name="Vera Lee")
    emailed = django_user_model.objects.create_user("b@example.com", display_name="b@example.com")
    blank = django_user_model.objects.create_user("c@example.com")
    assert services.first_name(named) == "Vera"
    assert services.first_name(emailed) == "" and services.first_name(blank) == ""


def test_a_fresh_token_is_valid_and_names_only_the_first_name_and_level(climber):
    result = services.check(services.make_token(services.card_for(climber)))
    assert result.valid and result.first_name == "Vera" and result.level.number == 5


def test_a_token_shows_the_level_at_the_time_it_is_checked(volunteer, org):
    token = services.make_token(services.card_for(volunteer))
    assert services.check(token).level.number == 0
    give_hours(volunteer, org, 30)  # level 3, Cherry, starts at 30 h
    assert services.check(token).level.number == 3


def test_a_token_is_good_for_ten_minutes_and_then_expired(volunteer):
    now = timezone.now()
    token = services.make_token(services.card_for(volunteer), now)
    assert services.check(token, now + timedelta(minutes=9, seconds=59)).valid
    expired = services.check(token, now + timedelta(minutes=services.CARD_TOKEN_MINUTES))
    assert expired.status == "expired" and not expired.valid
    assert expired.first_name == "" and expired.level is None  # nothing about the person


def test_a_tampered_token_is_invalid(volunteer, stranger):
    card, now = services.card_for(volunteer), timezone.now()
    token = services.make_token(card, now)
    number, rest = token.split(".", 1)
    issued, signature = rest.split(":", 1)
    other = services.card_for(stranger).number
    tampered = [
        token[:-1] + ("A" if token[-1] != "A" else "B"),  # the signature changed
        f"{other}.{rest}",  # someone else's number under this signature
        f"{number}.{int(issued) + 3600}:{signature}",  # a later issue time under this signature
        f"{number}.{issued}",  # no signature
        f"{number}.{issued}:",
        token.upper() if token != token.upper() else token.lower(),
    ]
    for value in tampered:
        assert services.check(value, now).status == "invalid", value


def test_a_token_signed_with_another_salt_is_invalid(volunteer):
    card = services.card_for(volunteer)
    forged = signing.Signer(salt="something.else").sign(
        f"{card.number}.{int(timezone.now().timestamp())}"
    )
    assert services.check(forged).status == "invalid"


@pytest.mark.parametrize("token", ["", "x", "....", "a" * 500, "NOTATOKEN:abc", None])
def test_garbage_is_invalid(token):
    assert services.check(token).status == "invalid"


def test_a_token_from_the_future_is_invalid(volunteer):
    now = timezone.now()
    token = services.make_token(services.card_for(volunteer), now + timedelta(hours=1))
    assert services.check(token, now).status == "invalid"


def test_a_token_for_a_deleted_or_inactive_account_is_invalid(volunteer, stranger):
    card = services.card_for(volunteer)
    live = services.make_token(card)
    inactive = services.make_token(services.card_for(stranger))
    stranger.is_active = False
    stranger.save()
    assert services.check(inactive).status == "invalid" and services.check(live).valid
    volunteer.delete()
    assert services.check(live).status == "invalid"
    assert not Card.objects.filter(number=card.number).exists()


def test_download_my_data_includes_the_card_number_once_a_card_exists(volunteer):
    assert accounts.export_data(volunteer)["card"] is None
    card = services.card_for(volunteer)
    assert accounts.export_data(volunteer)["card"]["number"] == card.number
