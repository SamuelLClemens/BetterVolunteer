"""The crew pages (slice SO1): they answer 404 while the switch is off, a visitor is sent to log in, a member starts a crew, a friend joins by the link, the leader manages it, and the page is private to its members."""

import pytest
from django.urls import reverse

from apps.crews import rules
from apps.crews.models import Crew

pytestmark = pytest.mark.django_db

OFF = [
    ("get", "crews:mine", {}),
    ("post", "crews:new", {}),
    ("get", "crews:join", {"token": "x"}),
    ("get", "crews:page", {"pk": 1}),
    ("post", "crews:leave", {"pk": 1}),
    ("post", "crews:link", {"pk": 1}),
    ("post", "crews:remove", {"pk": 1, "user": 2}),
    ("post", "crews:sign_up", {"pk": 1, "event": 1}),
    ("post", "crews:confirm", {"event": 1}),
    ("post", "crews:release", {"event": 1}),
    ("post", "crews:buddy_share", {"event": 1}),
    ("post", "crews:buddy_cancel", {"hold": 1}),
    ("get", "crews:buddy_claim", {"token": "x"}),
]


@pytest.mark.parametrize(("method", "name", "kwargs"), OFF)
def test_every_page_is_a_404_while_both_switches_are_off(client, volunteer, method, name, kwargs):
    client.force_login(volunteer)
    assert getattr(client, method)(reverse(name, kwargs=kwargs)).status_code == 404


def test_the_buddy_switch_does_not_open_the_crew_pages(client, buddy_on, volunteer):
    client.force_login(volunteer)
    assert client.get(reverse("crews:mine")).status_code == 404
    assert (
        client.get(reverse("crews:buddy_claim", kwargs={"token": "x"})).status_code == 404
    )  # no such link


@pytest.mark.parametrize(
    ("name", "kwargs"),
    [("crews:mine", {}), ("crews:page", {"pk": 1}), ("crews:join", {"token": "x"})],
)
def test_a_visitor_is_sent_to_log_in(client, crews_on, name, kwargs):
    response = client.get(reverse(name, kwargs=kwargs))
    assert response.status_code == 302 and reverse("accounts:login") in response["Location"]


def test_a_member_starts_a_crew_and_reads_its_private_page(client, crews_on, volunteer):
    client.force_login(volunteer)
    made = client.post(reverse("crews:new"), {"name": "Sunday crew"})
    crew = Crew.objects.get()
    assert made.status_code == 302 and made["Location"] == reverse(
        "crews:page", kwargs={"pk": crew.pk}
    )
    page = client.get(made["Location"]).content.decode()
    for words in ("Sunday crew", "Crew level 1", "Vera", "Leader", "https://wa.me/?text="):
        assert words in page
    assert reverse("crews:join", kwargs={"token": crew.invite_token}) in page
    assert "Sunday crew" in client.get(reverse("crews:mine")).content.decode()


def test_a_crew_needs_a_name(client, crews_on, volunteer):
    client.force_login(volunteer)
    client.post(reverse("crews:new"), {"name": "  "})
    assert not Crew.objects.exists()


def test_a_friend_joins_by_the_link(client, crew, outsider):
    client.force_login(outsider)
    url = reverse("crews:join", kwargs={"token": crew.invite_token})
    page = client.get(url).content.decode()
    assert "Join Saturday pals" in page and "3 of 12 members" in page
    assert client.post(url).status_code == 302
    assert crew.members.filter(user=outsider).exists()
    again = client.get(url)  # a member who opens the link again goes to the crew
    assert again["Location"] == reverse("crews:page", kwargs={"pk": crew.pk})


def test_a_wrong_link_is_a_404_page_with_the_reason(client, crews_on, outsider):
    client.force_login(outsider)
    response = client.get(reverse("crews:join", kwargs={"token": "nonsense"}))
    assert response.status_code == 404 and "does not work" in response.content.decode()


def test_the_crew_page_is_a_404_for_anyone_who_is_not_in_the_crew(
    client, crew, outsider, staff_user
):
    for person in (outsider, staff_user):
        client.force_login(person)
        assert client.get(reverse("crews:page", kwargs={"pk": crew.pk})).status_code == 404
        assert client.post(reverse("crews:leave", kwargs={"pk": crew.pk})).status_code == 404


def test_the_leader_replaces_the_link_and_removes_a_member(
    client, crew, volunteer, second_volunteer
):
    client.force_login(volunteer)
    old = crew.invite_token
    client.post(reverse("crews:link", kwargs={"pk": crew.pk}))
    crew.refresh_from_db()
    assert crew.invite_token != old
    assert client.get(reverse("crews:join", kwargs={"token": old})).status_code == 404
    client.post(reverse("crews:remove", kwargs={"pk": crew.pk, "user": second_volunteer.pk}))
    assert not crew.members.filter(user=second_volunteer).exists()


def test_another_member_cannot_do_the_leaders_things(client, crew, second_volunteer, third):
    client.force_login(second_volunteer)
    old = crew.invite_token
    client.post(reverse("crews:link", kwargs={"pk": crew.pk}))
    client.post(reverse("crews:remove", kwargs={"pk": crew.pk, "user": third.pk}))
    crew.refresh_from_db()
    assert crew.invite_token == old and crew.members.filter(user=third).exists()


def test_a_member_leaves(client, crew, second_volunteer):
    client.force_login(second_volunteer)
    response = client.post(reverse("crews:leave", kwargs={"pk": crew.pk}))
    assert response.status_code == 302
    assert not crew.members.filter(user=second_volunteer).exists()
    assert [made.pk for made in rules.mine(second_volunteer)] == []


def test_the_page_of_a_full_crew_offers_no_link(client, crew, volunteer, django_user_model):
    for number in range(9):
        rules.join(
            django_user_model.objects.create_user(f"f{number}@example.com", display_name="F"),
            crew.invite_token,
        )
    client.force_login(volunteer)
    page = client.get(reverse("crews:page", kwargs={"pk": crew.pk})).content.decode()
    assert "the most a crew holds" in page and "https://wa.me/" not in page
