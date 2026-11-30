"""The recap invites the crew (SO3), the done-when row: a business hosts a social linked to a day, and the recap lets a member ask the crew. A minor is never invited, nobody who said "Not for me" is asked again, and no personal data reaches the business."""

import pytest
from django.urls import reverse

from apps.belonging import config as belonging_config
from apps.belonging.models import Recap
from apps.crews.models import CrewDay
from apps.notify.models import Notice
from apps.socials import invites

from .conftest import go, minor, was_there

pytestmark = pytest.mark.django_db


@pytest.fixture
def crew_on_the_day(crew, day, volunteer, second_volunteer, third, social):
    CrewDay.objects.create(crew=crew, event=day, signed_by=volunteer)
    was_there(day, volunteer, second_volunteer, third)
    return crew


def notices_for(user):
    return Notice.objects.filter(user=user, kind="social_invite")


def test_the_recap_invites_the_crew(
    client, monkeypatch, crew_on_the_day, social, day, volunteer, second_volunteer, third
):
    monkeypatch.setattr(belonging_config, "recaps_enabled", lambda: True)
    Recap.objects.create(
        user=volunteer, event=day, checked_out_at=day.ends_at, shared_with="only_me"
    )
    client.force_login(volunteer)
    body = client.get(reverse("belonging:recap", kwargs={"event": day.pk})).content.decode()
    assert "After the day: a social" in body and crew_on_the_day.name in body
    response = client.post(
        reverse("socials:ask_crew", kwargs={"pk": social.pk, "crew": crew_on_the_day.pk})
    )
    assert response.status_code == 302
    assert notices_for(second_volunteer).count() == 1 and notices_for(third).count() == 1
    assert not notices_for(volunteer).exists()


def test_asking_twice_sends_one_notice(crew_on_the_day, social, volunteer, second_volunteer):
    invites.invite(volunteer, social.pk, crew_on_the_day.pk)
    invites.invite(volunteer, social.pk, crew_on_the_day.pk)
    assert notices_for(second_volunteer).count() == 1


def test_a_minor_is_never_invited(
    crew_on_the_day, social, volunteer, second_volunteer, third, monkeypatch
):
    minor(monkeypatch, second_volunteer)
    assert invites.invite(volunteer, social.pk, crew_on_the_day.pk) == 1
    assert not notices_for(second_volunteer).exists() and notices_for(third).count() == 1


def test_a_member_who_said_no_is_not_asked(crew_on_the_day, social, day, volunteer, third):
    go(day, third, social, "no")
    invites.invite(volunteer, social.pk, crew_on_the_day.pk)
    assert not notices_for(third).exists()


def test_a_crew_member_who_was_not_on_the_day_is_not_asked(
    crew, social, day, volunteer, second_volunteer
):
    CrewDay.objects.create(crew=crew, event=day, signed_by=volunteer)
    was_there(day, volunteer)
    assert invites.invite(volunteer, social.pk, crew.pk) == 0
    assert not notices_for(second_volunteer).exists()


def test_a_crew_that_did_not_sign_up_for_the_day_cannot_be_asked(crew, social, day, volunteer):
    was_there(day, volunteer)
    from apps.orgs.services import RuleError

    with pytest.raises(RuleError):
        invites.invite(volunteer, social.pk, crew.pk)


def test_nothing_is_sent_while_crews_are_off(
    client, social, day, volunteer, second_volunteer, monkeypatch
):
    from apps.crews import config as crews_config

    monkeypatch.setattr(crews_config, "crews_enabled", lambda: False)
    was_there(day, volunteer)
    assert invites.crews_for(volunteer, day) == []
