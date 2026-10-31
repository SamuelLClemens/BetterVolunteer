"""Community rules: who may see whom (a member who did not opt in, a person who did not, another nonprofit's volunteers, the owner), follow and hide, and that nothing is lost when the switch goes off."""

import json
from dataclasses import replace

import pytest

from apps.hours.models import HourEntry
from apps.social import limits as limits_module
from apps.social import meet, services
from apps.social.models import Follow, Hidden

from .conftest import code_of, opt_in, past_day, worked


def seen_by(user):
    return meet.met_ids(user)


def test_the_numbers_are_the_founders_draft_and_sensible():
    data = json.loads(limits_module.SOURCE.read_text(encoding="utf-8"))
    assert next(iter(data)) == "_status" and data["_status"] == "DRAFT: founder to confirm"
    found = limits_module.limits()
    assert found.window_days > 0 and found.max_day_size >= 2
    assert found.max_suggestions > 0 and found.max_following > 0


def test_the_switch_is_off_until_the_member_turns_it_on(volunteer):
    pref = services.preference_for(volunteer)
    assert pref.discoverable is False and pref.discoverable_since is None
    assert len(pref.code) == 12 and volunteer.email not in pref.code


def test_a_shared_verified_day_suggests_each_to_the_other_only_when_both_opted_in(
    shared_day, volunteer, second_volunteer
):
    assert seen_by(volunteer) == [] and seen_by(second_volunteer) == []
    opt_in(volunteer)
    assert seen_by(volunteer) == [], "Walt did not opt in, so Vera sees nobody"
    assert seen_by(second_volunteer) == [], "a person who did not opt in sees nobody either"
    opt_in(second_volunteer)
    assert seen_by(volunteer) == [second_volunteer.pk]
    assert seen_by(second_volunteer) == [volunteer.pk]
    services.set_discoverable(volunteer, False)
    assert seen_by(volunteer) == [] and seen_by(second_volunteer) == []


def test_only_verified_hours_on_the_same_volunteer_day_count(org, volunteer, second_volunteer):
    opt_in(volunteer, second_volunteer)
    day = past_day(org)
    worked(volunteer, day)
    waiting = worked(second_volunteer, day, status="pending")
    assert seen_by(volunteer) == [], "waiting hours do not count"
    waiting.status, waiting.decided_at = "declined", waiting.created_at
    waiting.save()
    assert seen_by(volunteer) == [], "declined hours do not count"
    worked(second_volunteer, past_day(org, days=12))
    assert seen_by(volunteer) == [], "a different day, even at the same nonprofit, is not shared"
    for person in (volunteer, second_volunteer):  # hours with no volunteer day behind them
        HourEntry.objects.create(
            user=person,
            org=org,
            worked_on=day.starts_at.date(),
            minutes=60,
            status="verified",
            decided_at=day.created_at,
        )
    assert seen_by(volunteer) == []


def test_volunteers_of_another_nonprofit_never_appear(org, rival, volunteer, second_volunteer):
    opt_in(volunteer, second_volunteer)
    worked(volunteer, past_day(org))
    worked(second_volunteer, past_day(rival))
    assert seen_by(volunteer) == [] and seen_by(second_volunteer) == []


def test_the_owner_of_a_nonprofit_is_not_a_back_door(
    shared_day, owner, volunteer, second_volunteer
):
    opt_in(owner, volunteer, second_volunteer)
    assert seen_by(owner) == [], "running the nonprofit is not volunteering beside people"
    assert owner.pk not in seen_by(volunteer)


def test_an_old_shared_day_makes_no_suggestion_but_the_two_can_still_follow(
    org, volunteer, second_volunteer
):
    opt_in(volunteer, second_volunteer)
    day = past_day(org, days=400)
    worked(volunteer, day)
    worked(second_volunteer, day)
    assert seen_by(volunteer) == []
    services.follow(volunteer, code_of(second_volunteer))
    assert services.following_ids(volunteer) == [second_volunteer.pk]


def test_a_crowded_day_makes_no_suggestion(monkeypatch, org, volunteer, second_volunteer, stranger):
    opt_in(volunteer, second_volunteer, stranger)
    day = past_day(org)
    for person in (volunteer, second_volunteer):
        worked(person, day)
    assert seen_by(volunteer) == [second_volunteer.pk]
    monkeypatch.setattr(meet, "limits", lambda: replace(limits_module.limits(), max_day_size=2))
    worked(stranger, day)  # three verified volunteers on a day that allows two
    assert seen_by(volunteer) == [] and seen_by(stranger) == []


def test_the_most_recent_shared_day_comes_first(org, volunteer, second_volunteer, stranger):
    opt_in(volunteer, second_volunteer, stranger)
    older, newer = past_day(org, days=30), past_day(org, days=5)
    worked(volunteer, older)
    worked(volunteer, newer)
    worked(second_volunteer, older)
    worked(stranger, newer)
    assert seen_by(volunteer) == [stranger.pk, second_volunteer.pk]


def test_not_now_hides_both_ways_and_show_again_undoes_it(shared_day, volunteer, second_volunteer):
    opt_in(volunteer, second_volunteer)
    services.hide(volunteer, code_of(second_volunteer))
    services.hide(volunteer, code_of(second_volunteer))  # twice is one hide
    assert Hidden.objects.count() == 1
    assert seen_by(volunteer) == [] and seen_by(second_volunteer) == []
    services.unhide(volunteer, code_of(second_volunteer))
    assert seen_by(volunteer) == [second_volunteer.pk]
    assert seen_by(second_volunteer) == [volunteer.pk]
    with pytest.raises(services.Unavailable):
        services.unhide(volunteer, code_of(second_volunteer))


def test_follow_needs_a_shared_day_and_both_to_have_opted_in(
    shared_day, volunteer, second_volunteer, stranger
):
    opt_in(volunteer, stranger)
    walt = code_of(second_volunteer)
    for code in (walt, code_of(stranger), code_of(volunteer), "nosuchcode1"):
        with pytest.raises(services.Unavailable):  # one answer for every reason
            services.follow(volunteer, code)
    opt_in(second_volunteer)
    services.follow(volunteer, walt)
    services.follow(volunteer, walt)  # twice is one follow
    assert Follow.objects.count() == 1
    assert services.following_ids(volunteer) == [second_volunteer.pk]
    assert services.follower_count(second_volunteer) == 1


def test_a_member_who_did_not_opt_in_cannot_follow_or_hide(shared_day, volunteer, second_volunteer):
    opt_in(second_volunteer)
    with pytest.raises(services.Unavailable):
        services.follow(volunteer, code_of(second_volunteer))
    with pytest.raises(services.Unavailable):
        services.hide(volunteer, code_of(second_volunteer))
    assert Follow.objects.count() == 0 and Hidden.objects.count() == 0


def test_following_is_capped(monkeypatch, org, volunteer, second_volunteer, stranger):
    opt_in(volunteer, second_volunteer, stranger)
    day = past_day(org)
    for person in (volunteer, second_volunteer, stranger):
        worked(person, day)
    monkeypatch.setattr(
        services, "limits", lambda: replace(limits_module.limits(), max_following=1)
    )
    services.follow(volunteer, code_of(second_volunteer))
    with pytest.raises(services.LimitReached):
        services.follow(volunteer, code_of(stranger))
    services.follow(volunteer, code_of(second_volunteer))  # already followed: no error


def test_unfollow_removes_the_follow_and_a_second_try_is_unavailable(
    shared_day, volunteer, second_volunteer
):
    opt_in(volunteer, second_volunteer)
    services.follow(volunteer, code_of(second_volunteer))
    services.unfollow(volunteer, code_of(second_volunteer))
    assert services.following_ids(volunteer) == [] and Follow.objects.count() == 0
    with pytest.raises(services.Unavailable):
        services.unfollow(volunteer, code_of(second_volunteer))


def test_turning_the_switch_off_hides_but_keeps_every_follow_and_hide(
    shared_day, volunteer, second_volunteer
):
    opt_in(volunteer, second_volunteer)
    services.follow(volunteer, code_of(second_volunteer))
    services.set_discoverable(second_volunteer, False)
    assert services.following_ids(volunteer) == [], "Walt is hidden from Vera's list"
    assert services.follower_count(second_volunteer) == 1, "Walt still counts his own followers"
    assert Follow.objects.count() == 1, "the row is kept"
    services.set_discoverable(second_volunteer, True)
    assert services.following_ids(volunteer) == [second_volunteer.pk]
    services.hide(volunteer, code_of(second_volunteer))
    assert services.following_ids(volunteer) == [], "a hide removes the pair from the list"
    assert Follow.objects.count() == 1


def test_the_page_holds_nothing_about_others_until_the_member_opts_in(
    shared_day, volunteer, second_volunteer
):
    opt_in(second_volunteer)
    page = services.page(volunteer, lambda code: f"https://example.test/invite/{code}/")
    assert page.suggestions == [] and page.following == [] and page.hidden == []
    assert page.followers == 0 and page.invite["url"].endswith(f"/invite/{page.preference.code}/")
    opt_in(volunteer)
    page = services.page(volunteer, lambda code: f"https://example.test/invite/{code}/")
    assert [person.name for person in page.suggestions] == ["Walt"]
    assert page.suggestions[0].profile_handle == "", "a private profile is not linked"


def test_a_public_profile_is_linked_and_a_private_one_is_not(
    shared_day, volunteer, second_volunteer
):
    from apps.profiles import services as profiles

    opt_in(volunteer, second_volunteer)
    profiles.set_visibility(second_volunteer, "public")
    (person,) = meet.cards(seen_by(volunteer))
    assert person.profile_handle == profiles.profile_for(second_volunteer).handle
    profiles.set_visibility(second_volunteer, "private")
    (person,) = meet.cards(seen_by(volunteer))
    assert person.profile_handle == ""


def test_a_card_for_someone_who_never_opted_in_or_closed_their_account_is_not_drawn(
    shared_day, volunteer, second_volunteer
):
    opt_in(volunteer)
    assert meet.cards([second_volunteer.pk]) == []
    opt_in(second_volunteer)
    second_volunteer.is_active = False
    second_volunteer.save()
    assert meet.cards([second_volunteer.pk]) == [] and seen_by(volunteer) == []


def test_download_my_data_lists_the_switch_and_the_people_still_visible(
    shared_day, volunteer, second_volunteer
):
    assert services.export(volunteer) is None
    opt_in(volunteer, second_volunteer)
    services.follow(volunteer, code_of(second_volunteer))
    data = services.export(volunteer)
    assert data["discoverable"] is True and data["following"] == ["Walt"]
    services.set_discoverable(second_volunteer, False)
    assert services.export(volunteer)["following"] == []


def test_deleting_an_account_removes_its_switch_follows_and_hides(
    shared_day, volunteer, second_volunteer
):
    opt_in(volunteer, second_volunteer)
    services.follow(volunteer, code_of(second_volunteer))
    services.hide(second_volunteer, code_of(volunteer))
    second_volunteer.delete()
    assert Follow.objects.count() == 0 and Hidden.objects.count() == 0
    assert seen_by(volunteer) == []
