"""Review rules: only verified volunteers review, one review each, the nonprofit replies once, anyone signed in may report, and staff hiding takes a review off the public list."""

import pytest

from apps.orgs.services import RuleError
from apps.ratings import services
from apps.ratings.models import Review

from .conftest import member_of, verified


def test_a_verified_volunteer_reviews_and_rewrites_the_one_review(org, volunteer, served):
    first = services.save_review(volunteer, org, 4, " Warm welcome ", {"safety": 5, "impact": None})
    assert (first.stars, first.body, first.safety, first.impact) == (4, "Warm welcome", 5, None)
    second = services.save_review(volunteer, org, 2, "Changed my mind")
    assert second.pk == first.pk and second.stars == 2 and second.safety is None
    assert Review.objects.count() == 1


@pytest.mark.parametrize("who", ["stranger", "owner", "staff_user"])
def test_people_without_verified_hours_or_on_the_team_cannot_review(org, request, who, served):
    person = request.getfixturevalue(who)
    with pytest.raises(RuleError):
        services.save_review(person, org, 5)
    assert not Review.objects.exists()


def test_waiting_hours_do_not_open_a_review(org, volunteer):
    from apps.hours.tests.conftest import log_hours

    log_hours(volunteer, org)  # logged, not yet verified
    assert "verified hours" in services.standing_block(volunteer, org)


def test_only_approved_nonprofits_can_be_reviewed(volunteer, other_org, pending_org, served):
    for target in (other_org, pending_org):
        assert services.standing_block(volunteer, target) is not None
        with pytest.raises(RuleError):
            services.save_review(volunteer, target, 5)


def test_a_hidden_review_stays_hidden_when_its_author_edits_it(org, volunteer, served):
    review = services.save_review(volunteer, org, 1, "Awful")
    Review.objects.filter(pk=review.pk).update(status="hidden")
    services.save_review(volunteer, org, 2, "Still awful")
    review.refresh_from_db()
    assert review.status == "hidden" and review.stars == 2
    assert list(services.public_reviews(org)) == []


def test_the_public_list_and_summary_count_only_published_reviews(
    org, volunteer, served, second_volunteer, coordinator
):
    verified(second_volunteer, org, coordinator)
    services.save_review(volunteer, org, 5, "", {"safety": 4})
    other = services.save_review(second_volunteer, org, 2, "", {"safety": 2})
    summary = services.summary(org)
    assert (summary["count"], summary["average"]) == (2, 3.5)
    assert summary["aspects"] == [("Safety", 3.0)]
    Review.objects.filter(pk=other.pk).update(status="hidden")
    assert services.summary(org)["average"] == 5.0
    assert [r.user for r in services.public_reviews(org)] == [volunteer]


def test_no_summary_until_there_is_a_review(org):
    assert services.summary(org) is None


def test_the_nonprofit_replies_once_and_only_owners_and_admins_reply(
    org, volunteer, served, owner, admin_user, coordinator, rival
):
    review = services.save_review(volunteer, org, 3, "Fine")
    with pytest.raises(RuleError):
        services.reply(member_of(org, coordinator), review, "Thanks")
    with pytest.raises(RuleError):
        services.reply(member_of(rival, rival.memberships.first().user), review, "Not ours")
    with pytest.raises(RuleError):
        services.reply(member_of(org, owner), review, "   ")
    services.reply(member_of(org, owner), review, " Thank you ")
    review.refresh_from_db()
    assert (review.reply, review.replied_by) == ("Thank you", owner) and review.replied_at
    with pytest.raises(RuleError):
        services.reply(member_of(org, admin_user), review, "Again")


def test_a_hidden_review_takes_no_reply(org, volunteer, served, owner):
    review = services.save_review(volunteer, org, 3)
    Review.objects.filter(pk=review.pk).update(status="hidden")
    with pytest.raises(RuleError):
        services.reply(member_of(org, owner), review, "Hello")


def test_reports_are_one_each_and_never_hide(org, volunteer, served, stranger):
    review = services.save_review(volunteer, org, 1, "Rude")
    assert services.report(stranger, review, "abusive", "Insulting") is True
    assert services.report(stranger, review, "other") is False
    with pytest.raises(RuleError):
        services.report(volunteer, review, "other")
    with pytest.raises(RuleError):
        services.report(stranger, review, "nonsense")
    review.refresh_from_db()
    assert review.is_published and review.reports.count() == 1


def test_deleting_a_review_removes_it_and_its_reports(org, volunteer, served, stranger):
    review = services.save_review(volunteer, org, 1)
    services.report(stranger, review, "other")
    assert services.delete_review(volunteer, org) is True
    assert services.delete_review(volunteer, org) is False
    assert not Review.objects.exists()


def test_reviewable_lists_nonprofits_with_verified_hours_and_the_review_written(
    org, rival, volunteer, served
):
    assert services.reviewable(volunteer) == [(org, None)]
    review = services.save_review(volunteer, org, 4)
    assert services.reviewable(volunteer) == [(org, review)]


def test_a_public_review_shows_only_a_first_name(volunteer):
    volunteer.display_name = "Vera Quinn"
    assert services.first_name(volunteer) == "Vera"
    volunteer.display_name = ""
    assert services.first_name(volunteer) == "A volunteer"
