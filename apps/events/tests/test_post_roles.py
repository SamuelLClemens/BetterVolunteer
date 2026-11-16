"""Posting an opportunity with roles (OP1): a repeating role with two skills in three requests, an ongoing and an online role, a private site, starters, copying, approvals, and who may do what."""

from datetime import date, timedelta

from django.urls import reverse

from apps.events.models import Event, Role, RoleEntry, SignUp

from .conftest import detail_url, manage_url
from .test_manage import payload


def role_fields(**changes):
    data = {
        "role-name": "Driver",
        "role-spots": "4",
        "role-mode": "instant",
        "role-skills_required": ["driving", "first-aid"],
        "role-bring": "A valid licence",
    }
    return {**data, **changes}


def test_a_repeating_role_with_two_skills_posts_in_three_requests(client, org, owner):
    client.force_login(owner)
    assert client.get(manage_url("new", org)).status_code == 200  # 1
    post = payload(repeat="weekly", repeat_until="2035-06-04", **role_fields())
    response = client.post(manage_url("new", org), post)  # 2
    assert response.status_code == 302
    assert client.get(response["Location"]).status_code == 200  # 3
    days = list(Event.objects.filter(org=org))
    assert len(days) == 4  # 14 and 21 and 28 May, 4 June
    for day in days:
        role = day.roles.get()
        assert (
            role.name == "Driver" and role.spots == 4 and role.required == ["driving", "first-aid"]
        )
        assert role.bring == "A valid licence"


def test_a_day_without_role_fields_posts_as_before(client, org, owner):
    client.force_login(owner)
    assert client.post(manage_url("new", org), payload()).status_code == 302
    assert Event.objects.get().roles.count() == 0


def test_a_skill_that_is_not_in_the_list_is_refused(client, org, owner):
    client.force_login(owner)
    response = client.post(
        manage_url("new", org), payload(**role_fields(**{"role-skills_required": ["magic"]}))
    )
    assert response.status_code == 200 and not Event.objects.exists()


def test_a_skill_cannot_be_both_needed_and_nice(client, org, owner):
    client.force_login(owner)
    data = payload(**role_fields(**{"role-skills_nice": ["driving"]}))
    assert client.post(manage_url("new", org), data).status_code == 200
    assert not Event.objects.exists()


def test_an_ongoing_role_needs_no_date_and_stops_on_its_end_date(client, org, owner):
    client.force_login(owner)
    until = date.today() + timedelta(days=100)
    data = payload(
        kind="ongoing",
        starts_at="",
        ends_at="",
        open_until=until.isoformat(),
        schedule="Weekday mornings",
        **role_fields(),
    )
    assert client.post(manage_url("new", org), data).status_code == 302
    day = Event.objects.get()
    assert day.ongoing and day.local_end.date() == until
    page = client.get(detail_url(day)).content.decode()
    assert "Ongoing, offered until" in page and "Weekday mornings" in page


def test_an_online_role_needs_no_address_and_has_no_pin(client, org, owner):
    client.force_login(owner)
    data = payload(remote="on", venue_name="", address="", pin="", **role_fields())
    assert client.post(manage_url("new", org), data).status_code == 302
    day = Event.objects.get()
    assert day.remote and day.venue_name == "Online" and not day.pinnable
    html = client.get(detail_url(day)).content.decode()
    assert "OnlineEventAttendanceMode" in html and "VirtualLocation" in html
    assert "JobPosting" not in html


def test_a_place_still_needs_its_address(client, org, owner):
    client.force_login(owner)
    data = payload(address="", pin="")
    assert client.post(manage_url("new", org), data).status_code == 200
    assert not Event.objects.exists()


def test_a_private_site_is_saved_and_hidden(client, org, owner):
    client.force_login(owner)
    client.post(manage_url("new", org), payload(private_site="on", **role_fields()))
    assert Event.objects.get().private_site


def test_a_starter_fills_the_form_and_its_other_roles_follow_the_post(client, org, owner):
    client.force_login(owner)
    page = client.get(manage_url("new", org) + "?starter=food-pantry").content.decode()
    assert "Sorter and packer" in page and "Pantry shift" in page
    client.post(
        manage_url("new", org),
        payload(starter="food-pantry", **role_fields(**{"role-name": "Sorter and packer"})),
    )
    assert list(Role.objects.values_list("name", flat=True)) == [
        "Sorter and packer",
        "Distribution helper",
    ]


def test_paste_to_draft_opens_the_form_filled_in(client, org, owner):
    client.force_login(owner)
    text = "Sort donations at Riverside Pantry\nSaturday 14 Dec 2035, 10:00-13:00 at 12 Oak Street. Need 6 volunteers aged 18+. Bring closed shoes. Cooking helps."
    page = client.post(manage_url("paste", org), {"text": text}).content.decode()
    assert "2035-12-14T10:00" in page and "12 Oak Street" in page and "closed shoes" in page
    assert not Event.objects.exists()  # nothing is saved by pasting
    assert client.post(manage_url("paste", org), {"text": ""}).status_code == 200


def test_copying_a_day_makes_a_new_day_with_its_roles(client, org, owner):
    client.force_login(owner)
    client.post(manage_url("new", org), payload(**role_fields()))
    day = Event.objects.get()
    response = client.post(manage_url("duplicate", org, pk=day.pk))
    assert response.status_code == 302 and Event.objects.count() == 2
    assert Event.objects.exclude(pk=day.pk).get().roles.get().name == "Driver"


def test_the_team_answers_a_request_and_a_volunteer_cannot(client, org, owner, volunteer, rival):
    client.force_login(owner)
    client.post(manage_url("new", org), payload(**role_fields(**{"role-mode": "approval"})))
    day = Event.objects.get()
    role = day.roles.get()
    client.force_login(volunteer)
    assert (
        client.post(reverse("events:join", kwargs={"pk": day.pk}), {"role": role.pk}).status_code
        == 302
    )
    entry = RoleEntry.objects.get()
    url = manage_url("decide", org, pk=day.pk, eid=entry.pk, answer="approve")
    assert client.post(url).status_code == 404  # not on the team: the page does not exist
    client.force_login(rival.memberships.first().user)
    assert client.post(url).status_code == 404  # another nonprofit's team
    client.force_login(owner)
    assert client.post(url).status_code == 302
    assert SignUp.objects.get().user_id == volunteer.pk


def test_the_day_page_lists_the_roles_with_their_skills_and_a_join_button_for_each(
    client, org, owner, volunteer
):
    client.force_login(owner)
    client.post(
        manage_url("new", org), payload(**role_fields(**{"role-skills_nice": ["kindness"]}))
    )
    day = Event.objects.get()
    client.force_login(volunteer)
    page = client.get(detail_url(day)).content.decode()
    assert "Driving and delivery" in page and "First aid" in page and "Kindness" in page
    assert 'name="role"' in page and "Join this role" in page
    client.post(reverse("events:join", kwargs={"pk": day.pk}), {"role": day.roles.get().pk})
    assert "You are signed up for this role." in client.get(detail_url(day)).content.decode()


def test_joining_without_choosing_a_role_changes_nothing(client, org, owner, volunteer):
    client.force_login(owner)
    client.post(manage_url("new", org), payload(**role_fields()))
    day = Event.objects.get()
    client.force_login(volunteer)
    client.post(reverse("events:join", kwargs={"pk": day.pk}))
    assert not SignUp.objects.exists()


def test_a_role_can_be_added_changed_and_removed_from_the_edit_page(client, org, owner):
    client.force_login(owner)
    client.post(manage_url("new", org), payload())
    day = Event.objects.get()
    add = manage_url("role_new", org, pk=day.pk)
    assert (
        client.post(
            add,
            {"role-name": "Greeter", "role-mode": "instant", "role-skills_required": ["kindness"]},
        ).status_code
        == 302
    )
    role = Role.objects.get()
    assert "Greeter" in client.get(manage_url("edit", org, pk=day.pk)).content.decode()
    edit = manage_url("role_edit", org, pk=day.pk, rid=role.pk)
    client.post(edit, {"role-name": "Head greeter", "role-mode": "instant", "role-spots": "2"})
    assert Role.objects.get().name == "Head greeter" and Role.objects.get().required == []
    client.post(manage_url("role_delete", org, pk=day.pk, rid=role.pk))
    assert not Role.objects.exists()
