"""The nonprofit's volunteer list (NP2): only its own team reaches it, the counts come from its own days, tags and filters, the share of days came, skills and the CSV."""

import pytest

from apps.events.models import Role, RoleSkill
from apps.hours import report
from apps.orgs.models import Membership
from apps.profiles.models import MemberSkill, Profile
from apps.volunteers import services, stats

from .conftest import make_day, make_user, past_day, sign_up, team_url, with_settings

pytestmark = pytest.mark.django_db


def seen(client, user, name, organization, query=None, **kwargs):
    client.force_login(user)
    return client.get(team_url(name, organization, **kwargs), query or {})


def test_only_the_nonprofits_own_team_reaches_the_list(
    client, org, other_org, rival, owner, admin_user, coordinator, staff_user, stranger, volunteer
):
    sign_up(volunteer, past_day(org), came=True)
    assert client.get(team_url("list", org)).status_code == 302  # a visitor is sent to log in
    rival_owner = Membership.objects.get(org=rival, role="owner").user
    for outsider in (stranger, volunteer, rival_owner):  # nobody, a volunteer, another nonprofit
        assert seen(client, outsider, "list", org).status_code == 404, outsider
    for member in (owner, admin_user, coordinator, staff_user):  # the whole team reads
        assert seen(client, member, "list", org).status_code == 200, member
    assert seen(client, stranger, "list", other_org).status_code == 404  # a business has no list


def test_counts_come_from_the_nonprofits_own_days_only(org, rival, volunteer):
    sign_up(volunteer, past_day(org, 9), came=True)
    sign_up(volunteer, past_day(org, 8))  # signed up, did not come
    sign_up(volunteer, make_day(org))  # still to come
    sign_up(volunteer, past_day(rival, 7), came=True)  # another nonprofit's day never enters
    found = stats.roster(org)
    counts = found.people[volunteer.pk]
    assert (counts.days, counts.past, counts.came, counts.missed, counts.upcoming) == (
        3,
        2,
        1,
        1,
        1,
    )
    assert stats.roster(rival).people[volunteer.pk].days == 1


def test_a_cancelled_day_counts_for_nothing(org, volunteer):
    sign_up(volunteer, past_day(org, status="cancelled"))
    assert stats.roster(org).people == {}


def test_the_share_needs_enough_past_days(org, volunteer, monkeypatch):
    for ago, came in ((9, True), (8, True), (7, False)):
        sign_up(volunteer, past_day(org, ago), came=came)
    counts = stats.roster(org).people[volunteer.pk]
    assert counts.share(3) == 67 and counts.share(4) is None
    with_settings(monkeypatch, reliability_min_days=4)
    row = services.everyone(org, stats.roster(org))[0]
    assert row.share is None  # too early to say


def test_filters_by_tag_by_coming_up_and_by_name(
    client, org, coordinator, volunteer, second_volunteer
):
    sign_up(volunteer, past_day(org), came=False)
    sign_up(second_volunteer, make_day(org))
    found = stats.roster(org)
    services.save(
        Membership.objects.get(org=org, user=coordinator),
        volunteer,
        found,
        "Driver, KITCHEN, driver",
    )

    def names(**filters):
        return [p.user.display_name for p in services.everyone(org, found, **filters)]

    assert names() == ["Walt", "Vera"]  # whoever comes next first
    assert names(tag="driver") == ["Vera"]
    assert names(who="missed") == ["Vera"] and names(who="upcoming") == ["Walt"]
    assert names(query="wal") == ["Walt"]
    assert services.tag_counts(org, found) == {"driver": 1, "kitchen": 1}


def test_tags_are_short_lower_case_and_few():
    cleaned = services.clean_tags(" Driver ,driver, " + "x" * 40 + ",a,b,c,d,e")
    assert cleaned[0] == "driver" and len(cleaned[1]) == 20 and len(cleaned) == 5


def test_the_list_page_shows_each_person_with_numbers(client, org, owner, volunteer):
    sign_up(volunteer, past_day(org), came=True)
    page = seen(client, owner, "list", org).content.decode()
    assert "Vera" in page and "Signed up" in page and "Too early to say" in page
    empty = seen(client, owner, "list", org, {"who": "upcoming"}).content.decode()
    assert "No one matches" in empty


def test_skills_used_here_and_declared_on_a_public_profile_only(
    org, owner, volunteer, second_volunteer
):
    day = past_day(org)
    role = Role.objects.create(event=day, name="Driver", spots=2)
    RoleSkill.objects.create(role=role, skill="driving")
    for person in (volunteer, second_volunteer):
        sign_up(person, day, came=True, role=role)
        MemberSkill.objects.create(user=person, skill="first_aid")
    Profile.objects.create(user=volunteer, handle="open-vera", visibility="public")
    Profile.objects.create(user=second_volunteer, handle="shut-walt", visibility="private")
    ids = [volunteer.pk, second_volunteer.pk]
    found = stats.roster(org)
    assert stats.used_skills(org, ids, found) == {
        volunteer.pk: ["driving"],
        second_volunteer.pk: ["driving"],
    }
    assert stats.declared_skills(ids) == {
        volunteer.pk: ["first_aid"]
    }  # a private profile shows none


def test_the_csv_has_no_email_no_note_and_hours_only_while_the_report_is_open(
    client, org, owner, staff_user, volunteer, notes_on, monkeypatch, django_user_model
):
    odd = make_user(django_user_model, "evil")
    odd.display_name = "=SUM(A1)"
    odd.save()
    for person in (volunteer, odd):
        sign_up(person, past_day(org), came=True)
    found = stats.roster(org)
    services.save(
        Membership.objects.get(org=org, user=owner), volunteer, found, "driver", "private words"
    )
    monkeypatch.setattr(report, "is_open", lambda: False)  # on by default since 2026-11-17
    assert (
        seen(client, staff_user, "csv", org).status_code == 403
    )  # staff read, they do not download
    body = seen(client, owner, "csv", org).content.decode()
    assert "vera@example.com" not in body and "private words" not in body
    assert "'=SUM(A1)" in body and "driver" in body and "Verified minutes" not in body
    monkeypatch.setattr(report, "is_open", lambda: True)
    assert "Verified minutes" in seen(client, owner, "csv", org).content.decode()
    assert "no-store" in seen(client, owner, "csv", org).headers["Cache-Control"]


def test_the_hours_report_link_stays_off_until_the_switch_is(
    client, org, owner, volunteer, monkeypatch
):
    sign_up(volunteer, past_day(org), came=True)
    monkeypatch.setattr(report, "is_open", lambda: False)  # on by default since 2026-11-17
    assert "Hours report" not in seen(client, owner, "list", org).content.decode()
    monkeypatch.setattr(report, "is_open", lambda: True)
    assert "Hours report" in seen(client, owner, "list", org).content.decode()
