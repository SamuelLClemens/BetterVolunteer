"""Donate my benefits and Claim or Donate for each unlocked level (owner's request of 2026-11-02): saved per member, off by default, changeable, never for a locked level, never another member's, kept with the data export and deleted with the account."""

import pytest
from django.test import Client

from apps.accounts import services as accounts
from apps.rewards import choices
from apps.rewards.models import BenefitChoice, DonateSetting

from .conftest import give_hours

PAGE = "/en/rewards/"
SWITCH = "/en/rewards/donate/"


def choose_url(level):
    return f"/en/rewards/choose/{level}/"


def test_the_switch_is_off_until_the_member_turns_it_on(member_with, client, volunteer):
    member_with(40)
    html = client.get(PAGE).content.decode()
    assert "Turn on Donate my benefits" in html and "Donate my benefits is off" in html
    assert not DonateSetting.objects.filter(user=volunteer).exists()
    response = client.post(SWITCH, {"on": "1"})
    assert response.status_code == 302 and response["Location"] == "/en/rewards/#donate"
    assert choices.switch_is_on(volunteer)
    html = client.get(PAGE).content.decode()
    assert "Turn off Donate my benefits" in html and "Donate my benefits is on" in html
    assert "Donate my benefits is on. Thank you" in html  # the message after the change


def test_turning_it_off_keeps_every_explicit_choice(member_with, client, volunteer):
    member_with(40)
    client.post(choose_url(1), {"choice": "claim"})
    client.post(SWITCH, {"on": "1"})
    client.post(SWITCH, {"on": "0"})
    assert not choices.switch_is_on(volunteer)
    assert choices.saved(volunteer) == {1: "claim"}
    assert DonateSetting.objects.filter(user=volunteer).count() == 1


def test_with_the_switch_on_each_unlocked_card_donates_unless_the_member_claims(
    member_with, client
):
    member_with(40)
    client.post(SWITCH, {"on": "1"})
    html = client.get(PAGE).content.decode()
    two = html.split('id="level-2"')[1].split('<li class="reward')[0]
    assert 'value="donate" aria-pressed="true"' in two and "because your switch is on" in two
    client.post(choose_url(2), {"choice": "claim"})
    two = client.get(PAGE).content.decode().split('id="level-2"')[1].split('<li class="reward')[0]
    assert (
        'value="claim" aria-pressed="true"' in two and 'value="donate" aria-pressed="false"' in two
    )
    assert "You will claim this benefit" in two


def test_choosing_saves_one_row_for_the_level_and_can_be_changed(member_with, client, volunteer):
    member_with(40)
    response = client.post(choose_url(3), {"choice": "donate"})
    assert response.status_code == 302 and response["Location"] == "/en/rewards/?page=1#level-3"
    client.post(choose_url(3), {"choice": "claim"})
    assert list(BenefitChoice.objects.filter(user=volunteer).values_list("level", "choice")) == [
        (3, "claim")
    ]
    html = client.get(PAGE).content.decode()
    assert "You will claim this benefit" in html and "Saved." not in html


def test_a_locked_level_an_unknown_level_or_an_unknown_answer_saves_nothing(
    member_with, client, volunteer
):
    member_with(40)  # level 3
    for level, answer in ((4, "claim"), (99, "claim"), (0, "claim"), (1, "keep"), (1, "")):
        response = client.post(choose_url(level), {"choice": answer}, follow=True)
        assert response.status_code == 200
    assert not BenefitChoice.objects.filter(user=volunteer).exists()


def test_a_locked_level_shows_the_reason_after_the_refusal(member_with, client):
    member_with(40)
    html = client.post(choose_url(4), {"choice": "claim"}, follow=True).content.decode()
    assert "That benefit is still locked" in html


def test_a_visitor_cannot_save_anything(client, db):
    for url, data in ((SWITCH, {"on": "1"}), (choose_url(1), {"choice": "claim"})):
        response = client.post(url, data)
        assert response.status_code == 302 and "/login/" in response["Location"]
    assert not DonateSetting.objects.exists() and not BenefitChoice.objects.exists()


def test_the_endpoints_take_posts_only(member_with, client):
    member_with(40)
    assert client.get(SWITCH).status_code == 405
    assert client.get(choose_url(1)).status_code == 405


def test_a_post_without_the_csrf_token_is_refused(volunteer, org):
    give_hours(volunteer, org, 40)
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(volunteer)
    assert strict.post(SWITCH, {"on": "1"}).status_code == 403
    assert strict.post(choose_url(1), {"choice": "claim"}).status_code == 403
    assert not DonateSetting.objects.exists() and not BenefitChoice.objects.exists()


def test_one_members_choices_never_reach_another(client, volunteer, second_volunteer, org):
    give_hours(volunteer, org, 40)
    give_hours(second_volunteer, org, 40)
    client.force_login(volunteer)
    client.post(SWITCH, {"on": "1"})
    client.post(choose_url(1), {"choice": "claim"})
    client.force_login(second_volunteer)
    html = client.get(PAGE).content.decode()
    assert "Donate my benefits is off" in html and "Nothing chosen yet." in html
    assert choices.saved(second_volunteer) == {} and not choices.switch_is_on(second_volunteer)


def test_a_choice_for_a_level_no_longer_reached_is_kept_in_the_data(volunteer):
    BenefitChoice.objects.create(user=volunteer, level=9, choice="donate")
    assert choices.saved(volunteer) == {9: "donate"}


def test_the_data_export_lists_the_switch_and_the_choices(volunteer):
    assert choices.export(volunteer) is None  # nothing saved, nothing to list
    choices.set_switch(volunteer, True)
    BenefitChoice.objects.create(user=volunteer, level=2, choice="claim")
    assert choices.export(volunteer) == {
        "donate_my_benefits": True,
        "levels": [{"level": 2, "fruit": "Avocado", "choice": "claim"}],
    }
    assert accounts.export_data(volunteer)["benefit_choices"]["donate_my_benefits"] is True


def test_deleting_the_account_deletes_the_choices(volunteer):
    choices.set_switch(volunteer, True)
    BenefitChoice.objects.create(user=volunteer, level=1, choice="donate")
    volunteer.delete()
    assert not DonateSetting.objects.exists() and not BenefitChoice.objects.exists()


@pytest.mark.parametrize(("minutes", "ok"), [(479, False), (480, True)])
def test_the_service_checks_the_hours_itself(volunteer, minutes, ok):
    if ok:
        choices.choose(volunteer, 1, "claim", minutes)
        assert choices.saved(volunteer) == {1: "claim"}
    else:
        with pytest.raises(choices.Refused):
            choices.choose(volunteer, 1, "claim", minutes)
