"""The SO3 seed (an after-good social): the made-up bookshop hosts one accepted social after the closet's finished day, the three people who worked that day see it and a stranger does not, the crew of the three can be asked, the seed makes no notice and no hour, and it is safe to run twice."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.crews import config as crews_config
from apps.events.models import Event
from apps.hours.models import HourEntry
from apps.notify.models import Notice
from apps.sandbox.people import BY_KEY
from apps.socials import config, invites, member
from apps.socials.models import Social

pytestmark = pytest.mark.django_db


@pytest.fixture
def forced(monkeypatch):
    """The switches as the sandbox forces them ON (the test settings read the data file unforced); listed first in a test so that the seed runs with them on."""
    monkeypatch.setattr(config, "socials_enabled", lambda: True)
    monkeypatch.setattr(crews_config, "crews_enabled", lambda: True)


def person(key):
    return get_user_model().objects.get(email=BY_KEY[key].email)


def day():
    return Event.objects.get(title="Evening coat sort")


def test_one_accepted_social_after_the_finished_day(forced, seeded):
    social = Social.objects.get()
    assert (social.org.name, social.event, social.state) == ("Corner Bookshop", day(), "accepted")
    assert social.decided_by == person("ada") and social.created_by == person("rita")
    assert social.capacity == 10 and social.starts_at > day().ends_at


def test_the_three_who_worked_the_day_see_it_and_a_stranger_does_not(forced, seeded):
    for key in ("remy", "ines", "omar"):
        assert len(member.for_event(person(key), day())) == 1
    assert member.for_event(person("maya"), day()) == []


def test_remy_can_ask_the_crew_once(forced, seeded):
    social = Social.objects.get()
    (crew,) = invites.crews_for(person("remy"), day())
    assert crew.name == "Closet regulars"
    invites.invite(person("remy"), social.pk, crew.pk)
    invites.invite(person("remy"), social.pk, crew.pk)
    assert Notice.objects.filter(kind="social_invite").count() == 2  # Ines and Omar, once each


def test_the_seed_makes_no_notice_no_hour_and_is_safe_to_run_twice(forced, seeded):
    notices, hours = Notice.objects.count(), HourEntry.objects.count()
    call_command("seed_sandbox", verbosity=0)
    assert (Social.objects.count(), Notice.objects.count(), HourEntry.objects.count()) == (
        1,
        notices,
        hours,
    )
