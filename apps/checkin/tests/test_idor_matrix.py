"""BV2-7: an access matrix across the main object views. Rows are one object each (a volunteer, a day, a role, a check-in); columns are who asks. Only the right team may read or change an object; everyone else is sent to sign in or gets nothing, and an id from one organization never opens through another organization's address."""

import pytest
from django.urls import reverse

from apps.checkin.models import CheckIn
from apps.checkin.tests.conftest import arrive, running_day_for
from apps.events.models import Role


def _who(name, request):
    return None if name == "anonymous" else request.getfixturevalue(name)


def _as(client, user):
    if user is not None:
        client.force_login(user)
    return client


@pytest.fixture
def world(org, rival, volunteer, second_volunteer):
    day = running_day_for(org, volunteer)
    other_day = running_day_for(rival, second_volunteer)
    role = Role.objects.create(event=day, name="Greeter")
    other_role = Role.objects.create(event=other_day, name="Greeter")
    return {
        "org": org,
        "rival": rival,
        "day": day,
        "other_day": other_day,
        "role": role,
        "other_role": other_role,
        "volunteer": volunteer,
        "second_volunteer": second_volunteer,
    }


def team_pages(w):
    """(name, url): pages of the first organization that only its team may read."""
    o, d = w["org"].slug, w["day"].pk
    return [
        ("days", f"/en/o/{o}/manage/days/"),
        ("day edit", f"/en/o/{o}/manage/days/{d}/"),
        ("day code", f"/en/o/{o}/manage/days/{d}/code/"),
        ("day sheet", f"/en/o/{o}/manage/days/{d}/sheet/"),
        ("role edit", f"/en/o/{o}/manage/days/{d}/roles/{w['role'].pk}/"),
        ("volunteers", f"/en/o/{o}/manage/volunteers/"),
        ("volunteer", f"/en/o/{o}/manage/volunteers/{w['volunteer'].pk}/"),
        ("volunteers csv", f"/en/o/{o}/manage/volunteers/export.csv"),
    ]


@pytest.mark.django_db
@pytest.mark.parametrize("who", ["anonymous", "volunteer", "second_volunteer", "stranger"])
def test_outsiders_never_read_a_teams_pages(client, request, world, who):
    _as(client, _who(who, request))
    for name, url in team_pages(world):
        response = client.get(url)
        assert response.status_code in (302, 403, 404), (who, name, response.status_code)
        if response.status_code == 302:
            assert "/login/" in response["Location"], (who, name)
        assert b"Pantry shift" not in response.content, (who, name)


@pytest.mark.django_db
def test_another_nonprofits_owner_reads_nothing_of_this_team(client, world):
    rival_owner = world["rival"].memberships.get(role="owner").user
    client.force_login(rival_owner)
    for name, url in team_pages(world):
        response = client.get(url)
        assert response.status_code in (403, 404), (name, response.status_code)


@pytest.mark.django_db
def test_the_owner_reads_their_own_pages(client, owner, world):
    client.force_login(owner)
    for name, url in team_pages(world):
        assert client.get(url).status_code == 200, name


@pytest.mark.django_db
def test_an_object_id_does_not_open_through_another_organizations_address(client, owner, world):
    """The owner of the first nonprofit puts the second one's day, role or volunteer behind their own address."""
    client.force_login(owner)
    o = world["org"].slug
    d, role = world["other_day"].pk, world["other_role"].pk
    for url in (
        f"/en/o/{o}/manage/days/{d}/",
        f"/en/o/{o}/manage/days/{d}/code/",
        f"/en/o/{o}/manage/days/{d}/sheet/",
        f"/en/o/{o}/manage/days/{d}/roles/{role}/",
        f"/en/o/{o}/manage/days/{world['day'].pk}/roles/{role}/",  # own day, the other's role
        f"/en/o/{o}/manage/volunteers/{world['second_volunteer'].pk}/",
    ):
        assert client.get(url).status_code == 404, url
    for name in ("cancel", "duplicate"):
        url = reverse(f"events:{name}", kwargs={"org": o, "pk": d})
        assert client.post(url).status_code == 404, name
    delete = reverse("events:role_delete", kwargs={"org": o, "pk": world["day"].pk, "rid": role})
    assert client.post(delete).status_code == 404
    assert Role.objects.filter(pk=role).exists()
    world["other_day"].refresh_from_db()
    assert not world["other_day"].is_cancelled


@pytest.mark.django_db
def test_a_volunteer_cannot_change_a_team_page_by_posting(client, volunteer, world):
    client.force_login(volunteer)
    o, d = world["org"].slug, world["day"].pk
    for url in (
        f"/en/o/{o}/manage/days/{d}/cancel/",
        f"/en/o/{o}/manage/days/{d}/roles/{world['role'].pk}/delete/",
        f"/en/o/{o}/manage/days/{d}/message/",
    ):
        assert client.post(url, {"body": "x"}).status_code in (403, 404), url
    assert Role.objects.filter(pk=world["role"].pk).exists()


@pytest.mark.django_db
def test_check_in_belongs_to_the_person_who_joined(client, stranger, second_volunteer, world):
    """Someone who did not join the day cannot check in to it, and nobody reads or ends another person's check-in."""
    day = world["day"]
    for user in (stranger, second_volunteer):
        client.force_login(user)
        client.post(reverse("checkin:in", kwargs={"pk": day.pk}), {"agree": "1"})
        assert not CheckIn.objects.filter(event=day, user=user).exists()
        client.logout()
    # the volunteer checks in; another member's check-out and reading change nothing of it
    arrive(world["volunteer"], day)
    mine = CheckIn.objects.get(event=day, user=world["volunteer"])
    client.force_login(second_volunteer)
    for name in ("out", "reading"):
        client.post(
            reverse(f"checkin:{name}", kwargs={"pk": day.pk}),
            {"latitude": "30.2", "longitude": "-97.7", "accuracy": "5"},
        )
    mine.refresh_from_db()
    assert mine.is_open and mine.checked_out_at is None


@pytest.mark.django_db
def test_the_rotating_code_screen_and_the_table_screen_are_for_the_team(client, volunteer, world):
    client.force_login(volunteer)
    o, d = world["org"].slug, world["day"].pk
    for url in (f"/en/o/{o}/manage/days/{d}/code/", f"/en/o/{o}/manage/days/{d}/kiosk/"):
        assert client.get(url).status_code in (403, 404)
