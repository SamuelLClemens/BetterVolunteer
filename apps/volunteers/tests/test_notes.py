"""Private notes and tags (NP2): the note stays off until its switch is on, then only the nonprofit's own team reads it and only owners, admins and coordinators write it; the volunteer, other nonprofits and visitors never see it."""

import json

import pytest

from apps.accounts import services as accounts
from apps.orgs.models import Membership
from apps.volunteers import services, stats
from apps.volunteers.models import VolunteerNote

from .conftest import past_day, sign_up, team_url, with_settings

pytestmark = pytest.mark.django_db
NOTE = "Prefers mornings"


def open_detail(client, user, org, person):
    client.force_login(user)
    return client.get(team_url("detail", org, user_id=person.pk))


def post_detail(client, user, org, person, **data):
    client.force_login(user)
    return client.post(team_url("detail", org, user_id=person.pk), data)


def test_the_note_is_off_until_the_switch_is_on_but_tags_work(
    client, org, owner, volunteer, monkeypatch
):
    with_settings(monkeypatch, notes_enabled=False)  # this test checks the off state
    sign_up(volunteer, past_day(org), came=True)
    page = open_detail(client, owner, org, volunteer).content.decode()
    assert "Private note" not in page and 'name="tags"' in page
    post_detail(client, owner, org, volunteer, tags="Driver", note="never stored")
    row = VolunteerNote.objects.get(org=org, user=volunteer)
    assert row.tags == ",driver," and row.note == ""


def test_only_the_nonprofits_own_team_reads_a_note_and_only_the_runners_write_it(
    client, org, rival, owner, coordinator, staff_user, stranger, volunteer, notes_on
):
    sign_up(volunteer, past_day(org), came=True)
    assert (
        post_detail(client, coordinator, org, volunteer, tags="driver", note=NOTE).status_code
        == 302
    )
    for member in (owner, coordinator, staff_user):  # the whole team reads it
        assert NOTE in open_detail(client, member, org, volunteer).content.decode()
    post_detail(client, staff_user, org, volunteer, tags="x", note="staff words")  # staff only read
    assert VolunteerNote.objects.get(org=org, user=volunteer).note == NOTE
    rival_owner = Membership.objects.get(org=rival, role="owner").user
    for outsider in (
        stranger,
        volunteer,
        rival_owner,
    ):  # nobody, the person themself, another nonprofit
        assert open_detail(client, outsider, org, volunteer).status_code == 404, outsider
        assert post_detail(client, outsider, org, volunteer, tags="x", note="no").status_code == 404
    client.logout()
    assert client.get(team_url("detail", org, user_id=volunteer.pk)).status_code == 302
    assert VolunteerNote.objects.get(org=org, user=volunteer).note == NOTE


def test_a_note_is_in_no_list_no_csv_and_not_in_the_volunteers_own_export(
    client, org, owner, volunteer, notes_on
):
    sign_up(volunteer, past_day(org), came=True)
    post_detail(client, owner, org, volunteer, tags="driver", note=NOTE)
    assert NOTE not in client.get(team_url("list", org)).content.decode()
    assert NOTE not in client.get(team_url("csv", org)).content.decode()
    assert NOTE not in json.dumps(accounts.export_data(volunteer))


def test_each_nonprofit_keeps_its_own_note_and_switching_off_hides_them(
    org, rival, owner, volunteer, monkeypatch, notes_on
):
    sign_up(volunteer, past_day(org), came=True)
    sign_up(volunteer, past_day(rival), came=True)
    for place, words in ((org, NOTE), (rival, "Other words")):
        mine = Membership.objects.get(org=place, role="owner")
        services.save(mine, volunteer, stats.roster(place), "driver", words)
    here = services.everyone(org, stats.roster(org))[0]
    there = services.everyone(rival, stats.roster(rival))[0]
    assert (here.note, there.note) == (NOTE, "Other words")
    with_settings(monkeypatch, notes_enabled=False)
    assert services.everyone(org, stats.roster(org))[0].note == ""  # kept, but shown to no one


def test_a_person_who_never_signed_up_cannot_be_tagged(org, owner, stranger):
    mine = Membership.objects.get(org=org, role="owner")
    with pytest.raises(services.RuleError):
        services.save(mine, stranger, stats.roster(org), "driver")
    assert not VolunteerNote.objects.exists()
