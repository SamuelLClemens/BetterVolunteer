"""Talent search (TL1): nobody is found without opting in for that side, a minor never, a closed account never, the other country never; only the right roles of approved organizations search; and a filter never matches a part the member does not show to that side."""

import pytest

from apps.professional import parts
from apps.profiles.models import MemberSkill
from apps.quests import minors
from apps.talent import choices, search
from apps.talent.search import Filters

from .conftest import opt_in, verified_day

EVERY = (Filters(), Filters(skill="teaching"), Filters(cause="food"), Filters(hours=1))


def found(org, side, viewer, filters=None):
    results, _more = search.find(org, side, viewer, filters or Filters())
    return [r.ref for r in results]


def test_a_member_who_has_not_opted_in_is_never_found(
    member, employer, recruiter, org, other_org, both_on
):
    verified_day(org, member, minutes=600, skill="teaching", causes=("food",))
    for filters in EVERY:
        assert found(other_org, "employer", employer, filters) == []
        assert found(org, "nonprofit", recruiter, filters) == []
    row = opt_in(member, parts=parts.KEYS)  # a row with both flags off is still nobody's to find
    assert not row.open_to_work and not row.open_to_nonprofits
    for filters in EVERY:
        assert found(other_org, "employer", employer, filters) == []
        assert found(org, "nonprofit", recruiter, filters) == []


def test_each_flag_reaches_only_its_own_side(member, employer, recruiter, org, other_org, both_on):
    row = opt_in(member, work=True)
    assert found(other_org, "employer", employer) == [row.ref]
    assert found(org, "nonprofit", recruiter) == []  # open to work is not open to nonprofits
    row = opt_in(member, nonprofits=True)
    assert found(org, "nonprofit", recruiter) == [row.ref]
    assert found(other_org, "employer", employer) == []


def test_a_minor_is_never_found_and_cannot_opt_in(
    member, employer, recruiter, org, other_org, both_on, monkeypatch
):
    row = opt_in(member, work=True, nonprofits=True)
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == member.pk)
    assert found(other_org, "employer", employer) == []  # even with a row that says open
    assert found(org, "nonprofit", recruiter) == []
    row = opt_in(member, work=True, nonprofits=True)
    assert not row.open_to_work and not row.open_to_nonprofits


def test_a_closed_account_and_the_other_country_are_never_found(
    member, employer, other_org, both_on
):
    opt_in(member, work=True)
    member.country = "IL"
    member.save(update_fields=["country"])
    assert found(other_org, "employer", employer) == []
    member.country, member.is_active = "US", False
    member.save(update_fields=["country", "is_active"])
    assert found(other_org, "employer", employer) == []


def test_nothing_is_found_while_a_switch_is_off(member, employer, other_org, switches):
    switches(employer_search_enabled=True)
    opt_in(member, work=True)
    switches()
    assert found(other_org, "employer", employer) == []
    assert search.searcher(employer, other_org.slug) is None


def test_only_the_right_roles_of_an_approved_organization_search(
    employer, recruiter, cafe_staff, owner, staff_user, org, other_org, both_on
):
    assert search.searcher(employer, other_org.slug) == (other_org, "employer")
    assert search.searcher(recruiter, org.slug) == (org, "nonprofit")
    assert search.searcher(owner, org.slug) == (org, "nonprofit")
    assert search.searcher(cafe_staff, other_org.slug) is None  # staff of a business
    assert search.searcher(staff_user, org.slug) is None  # staff of a nonprofit
    assert search.searcher(recruiter, other_org.slug) is None  # not their organization
    other_org.status = "pending"
    other_org.save(update_fields=["status"])
    assert search.searcher(employer, other_org.slug) is None


@pytest.mark.parametrize("value", [1, 5, 10])
def test_a_hidden_hours_part_never_matches_an_hours_filter(
    value, member, employer, org, other_org, both_on
):
    verified_day(org, member, minutes=600, skill="teaching", causes=("food",))
    opt_in(member, work=True, parts=[parts.RECOGNITION])  # hours not shown to businesses
    assert found(other_org, "employer", employer, Filters(hours=value)) == []
    assert found(other_org, "employer", employer, Filters(skill="teaching")) == []
    assert found(other_org, "employer", employer, Filters(cause="food")) == []


def test_a_shown_hours_part_matches_its_filters(member, employer, org, other_org, both_on):
    verified_day(org, member, minutes=600, skill="teaching", causes=("food",))
    row = opt_in(member, work=True, parts=[parts.HOURS])
    assert found(other_org, "employer", employer, Filters(hours=10)) == [row.ref]
    assert found(other_org, "employer", employer, Filters(hours=11)) == []
    assert found(other_org, "employer", employer, Filters(skill="teaching")) == [row.ref]
    assert found(other_org, "employer", employer, Filters(cause="food")) == [row.ref]


def test_an_area_matches_only_when_the_member_shares_it(member, employer, other_org, both_on):
    area = "bos"
    row = opt_in(member, work=True)
    assert found(other_org, "employer", employer, Filters(area=area)) == []
    row = opt_in(member, work=True, area=True)
    assert found(other_org, "employer", employer, Filters(area=area)) == [row.ref]


def test_declared_skills_reach_nonprofits_and_never_businesses(
    member, employer, recruiter, org, other_org, both_on
):
    MemberSkill.objects.create(user=member, skill="teaching")
    row = opt_in(member, work=True, nonprofits=True)
    assert found(other_org, "employer", employer, Filters(skill="teaching")) == []
    assert found(org, "nonprofit", recruiter, Filters(skill="teaching")) == [row.ref]
    results, _more = search.find(other_org, "employer", employer, Filters())
    assert results[0].declared is None


def test_the_filters_are_skill_cause_hours_and_area_only():
    assert search.FILTERS == ("skill", "cause", "hours", "area")
    assert {f for f in Filters.__dataclass_fields__} == set(search.FILTERS)


def test_turning_a_flag_off_gives_a_new_reference(member, both_on):
    first = opt_in(member, work=True).ref
    assert opt_in(member, work=True).ref == first
    assert opt_in(member).ref != first
    assert choices.of(member).ref != first
