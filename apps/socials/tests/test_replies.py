"""Replying to a social (SO3): going is held to the size limit, "Not for me" is a way to decline for good, and each address answers 404 for anyone the social is not for."""

import pytest
from django.urls import reverse

from apps.orgs.services import RuleError
from apps.socials import replies
from apps.socials.models import Reply

from .conftest import was_there

pytestmark = pytest.mark.django_db


def post(client, social, answer):
    return client.post(reverse("socials:reply", kwargs={"pk": social.pk}), {"answer": answer})


def test_going_is_saved_and_can_be_repeated(social, day, volunteer):
    was_there(day, volunteer)
    replies.answer(volunteer, social.pk, "going")
    replies.answer(volunteer, social.pk, "going")
    assert replies.going_count(social) == 1


def test_the_size_limit_holds(social, day, volunteer, second_volunteer):
    social.capacity = 1
    social.save()
    was_there(day, volunteer, second_volunteer)
    replies.answer(volunteer, social.pk, "going")
    with pytest.raises(RuleError):
        replies.answer(second_volunteer, social.pk, "going")
    assert replies.is_full(social)


def test_a_member_who_is_going_keeps_the_place_when_it_is_full(social, day, volunteer):
    social.capacity = 1
    social.save()
    was_there(day, volunteer)
    replies.answer(volunteer, social.pk, "going")
    replies.answer(volunteer, social.pk, "going")
    assert replies.going_count(social) == 1


def test_a_stranger_to_the_day_cannot_reply(social, volunteer):
    with pytest.raises(RuleError):
        replies.answer(volunteer, social.pk, "going")


def test_the_page_saves_going_and_declining(client, social, day, volunteer):
    was_there(day, volunteer)
    client.force_login(volunteer)
    assert post(client, social, "going").status_code == 302
    assert Reply.objects.get(user=volunteer).answer == "going"
    assert post(client, social, "no").status_code == 302
    assert Reply.objects.get(user=volunteer).answer == "no"
    assert post(client, social, "going").status_code == 404  # declined for good


def test_the_page_is_a_404_for_a_member_who_was_not_there(client, social, volunteer):
    client.force_login(volunteer)
    assert post(client, social, "going").status_code == 404
    assert not Reply.objects.exists()


def test_a_visitor_is_sent_to_log_in(client, social):
    response = post(client, social, "going")
    assert response.status_code == 302 and "login" in response["Location"]


def test_the_page_is_a_404_while_the_switch_is_off(client, social, day, volunteer, monkeypatch):
    from apps.socials import config

    was_there(day, volunteer)
    monkeypatch.setattr(config, "socials_enabled", lambda: False)
    client.force_login(volunteer)
    assert post(client, social, "going").status_code == 404


def test_a_get_is_refused(client, social, day, volunteer):
    was_there(day, volunteer)
    client.force_login(volunteer)
    assert client.get(reverse("socials:reply", kwargs={"pk": social.pk})).status_code == 405
