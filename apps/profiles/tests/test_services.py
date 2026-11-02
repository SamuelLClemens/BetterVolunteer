"""Profile rules: private until the member chooses, who may view (anonymous, another member, the owner, staff, a closed account), the numbers from verified hours only, and the export."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone

from apps.accounts import services as accounts
from apps.events.models import EventCause
from apps.events.tests.conftest import make_day
from apps.hours.models import HourEntry
from apps.profiles import services
from apps.profiles.models import Profile

from .conftest import give_hours


def test_a_profile_is_created_on_first_use_private_with_a_random_handle(volunteer):
    profile = services.profile_for(volunteer)
    assert profile.visibility == "private" and profile.public_since is None
    assert len(profile.handle) == services.HANDLE_LENGTH
    assert set(profile.handle) <= set(services.HANDLE_ALPHABET)
    assert "vera" not in profile.handle and "example" not in profile.handle
    assert services.profile_for(volunteer).pk == profile.pk and Profile.objects.count() == 1


def test_every_member_gets_a_different_handle(volunteer, walt):
    assert services.profile_for(volunteer).handle != services.profile_for(walt).handle


def test_a_private_profile_is_seen_by_its_owner_alone(volunteer, walt, staff_user):
    profile = services.profile_for(volunteer)
    assert services.can_view(volunteer, profile)
    assert not services.can_view(AnonymousUser(), profile)
    assert not services.can_view(None, profile)
    assert not services.can_view(walt, profile)
    assert not services.can_view(staff_user, profile)  # staff use the admin, not a back door


def test_a_public_profile_is_seen_by_everyone_with_the_link(volunteer, walt, public_vera):
    for viewer in (volunteer, walt, AnonymousUser(), None):
        assert services.can_view(viewer, public_vera)


def test_a_closed_account_is_not_shown_even_when_it_was_public(volunteer, walt, public_vera):
    volunteer.is_active = False
    volunteer.save()
    public_vera.refresh_from_db()
    assert not services.can_view(walt, services.find(public_vera.handle))


def test_find_ignores_case_and_returns_none_for_an_unknown_handle(public_vera):
    assert services.find(public_vera.handle.upper()).pk == public_vera.pk
    assert services.find("nobody-here") is None


def test_going_public_records_when_and_going_private_again_clears_it(volunteer):
    services.set_visibility(volunteer, "public")
    assert Profile.objects.get().public_since is not None
    services.set_visibility(volunteer, "private")
    profile = Profile.objects.get()
    assert profile.visibility == "private" and profile.public_since is None


def test_any_other_visibility_is_refused_and_changes_nothing(volunteer):
    for bad in ("", "friends", "PUBLIC", None):
        with pytest.raises(ValueError):
            services.set_visibility(volunteer, bad)
    assert services.profile_for(volunteer).visibility == "private"


def test_choosing_for_one_member_never_touches_another(volunteer, walt):
    services.set_visibility(walt, "public")
    assert services.profile_for(volunteer).visibility == "private"


def test_a_new_member_has_nothing_to_count(volunteer):
    stats = services.stats_for(volunteer)
    assert (stats.minutes, stats.hours, stats.days, stats.nonprofits, stats.causes) == (
        0,
        0,
        0,
        0,
        0,
    )
    assert stats.is_empty


def test_only_verified_hours_count(volunteer, org):
    give_hours(volunteer, org, 3)
    give_hours(volunteer, org, 5, status="pending")
    give_hours(volunteer, org, 4, status="declined")
    give_hours(volunteer, org, 2, status="withdrawn")
    stats = services.stats_for(volunteer)
    assert stats.hours == 3 and stats.minutes == 180 and not stats.is_empty


def test_days_and_nonprofits_are_counted_once_each(volunteer, org, other_org):
    today = timezone.now().date()
    for org_, day in ((org, 1), (org, 1), (org, 2), (other_org, 2), (other_org, 9)):
        HourEntry.objects.create(
            user=volunteer,
            org=org_,
            worked_on=today - timedelta(days=day),
            minutes=60,
            status="verified",
            decided_at=timezone.now(),
        )
    stats = services.stats_for(volunteer)
    assert (stats.days, stats.nonprofits) == (3, 2)


def test_causes_come_from_the_volunteer_days_the_verified_hours_were_logged_against(volunteer, org):
    served = make_day(org)
    EventCause.objects.create(event=served, cause="food")
    EventCause.objects.create(event=served, cause="housing")
    other = make_day(org, title="Second shift")
    EventCause.objects.create(event=other, cause="food")
    unverified = make_day(org, title="Not verified")
    EventCause.objects.create(event=unverified, cause="health")
    today = timezone.now().date()
    for event, status, day in (
        (served, "verified", 1),
        (other, "verified", 2),
        (unverified, "pending", 3),
    ):
        HourEntry.objects.create(
            user=volunteer,
            org=org,
            event=event,
            worked_on=today - timedelta(days=day),
            minutes=120,
            status=status,
            decided_at=timezone.now() if status == "verified" else None,
        )
    give_hours(volunteer, org, 1)  # hours logged by hand carry no cause
    assert services.stats_for(volunteer).causes == 2


def test_the_page_data_follows_the_level_the_hours_reach(climber):
    view = services.build(services.profile_for(climber))
    assert view.name == "Vera" and view.initials == "V"
    assert view.standing.level.number == 4 and view.thermometer.next_number == 5
    assert view.stats.hours == 72


def test_the_page_is_bounded_in_queries(climber, django_assert_max_num_queries):
    profile = services.profile_for(climber)
    with django_assert_max_num_queries(5):
        services.build(profile)


def test_initials_are_up_to_two_capitals_and_empty_without_a_name(django_user_model):
    user = django_user_model.objects.create_user(
        "ana.maria@example.com", display_name="ana maria lopez"
    )
    assert services.build(services.profile_for(user)).initials == "AM"
    nameless = django_user_model.objects.create_user("nameless@example.com")
    view = services.build(services.profile_for(nameless))
    assert view.initials == "" and view.name == ""


def test_the_data_export_holds_the_handle_and_visibility_and_nothing_before_it_exists(volunteer):
    assert accounts.export_data(volunteer)["profile"] is None
    services.set_visibility(volunteer, "public")
    exported = accounts.export_data(volunteer)["profile"]
    assert exported["visibility"] == "public" and exported["handle"] == Profile.objects.get().handle


def test_deleting_the_account_deletes_the_profile(volunteer):
    services.profile_for(volunteer)
    volunteer.delete()
    assert Profile.objects.count() == 0
