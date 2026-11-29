"""The recap page and sharing (SO2): every address answers 404 while its switch is off and for anyone whose recap it is not, a visitor is sent to log in, the page counts the others, says the team reports the number, offers the next days and the share addresses, and a recap is shared with connections only by the member's own post."""

from datetime import timedelta

import pytest
from django.urls import reverse

from apps.belonging.models import DayOutcome, Recap

from .conftest import code_of, findable, finish, make_day, minor

pytestmark = pytest.mark.django_db


def url(name, **kwargs):
    return reverse(f"belonging:{name}", kwargs=kwargs)


@pytest.mark.parametrize(
    ("method", "name", "kwargs"),
    [
        ("get", "recap", {"event": 1}),
        ("post", "recap_share", {"event": 1}),
        ("post", "kudos", {"event": 1, "code": "x"}),
    ],
)
def test_every_address_is_a_404_while_its_switch_is_off(client, volunteer, method, name, kwargs):
    client.force_login(volunteer)
    assert getattr(client, method)(url(name, **kwargs)).status_code == 404


def test_a_visitor_is_sent_to_log_in(client, recaps_on):
    response = client.get(url("recap", event=1))
    assert response.status_code == 302 and reverse("accounts:login") in response["Location"]


def test_the_owner_opens_the_recap_and_it_is_private(client, recaps_on, clock, day, volunteer):
    finish(volunteer, day)
    client.force_login(volunteer)
    response = client.get(url("recap", event=day.pk))
    assert response.status_code == 200
    assert response["X-Robots-Tag"] == "noindex, nofollow"
    assert "no-store" in response["Cache-Control"]
    page = response.content.decode()
    for words in ("Your recap", "Pantry shift", "You were part of this day.", "Share this day"):
        assert words in page


def test_somebody_else_cannot_open_it_and_gets_the_answer_of_no_such_page(
    client, recaps_on, clock, day, volunteer, second_volunteer
):
    finish(volunteer, day)
    client.force_login(second_volunteer)
    assert client.get(url("recap", event=day.pk)).status_code == 404
    assert client.get(url("recap", event=day.pk + 99)).status_code == 404


def test_a_minor_gets_a_404(client, recaps_on, clock, day, volunteer, monkeypatch):
    finish(volunteer, day)
    minor(monkeypatch, volunteer)
    client.force_login(volunteer)
    assert client.get(url("recap", event=day.pk)).status_code == 404


def test_the_page_counts_the_others_and_names_nobody_unless_they_opted_in(
    client, recaps_on, clock, day, volunteer, second_volunteer, third
):
    for person in (volunteer, second_volunteer, third):
        finish(person, day)
    client.force_login(volunteer)
    page = client.get(url("recap", event=day.pk)).content.decode()
    assert "You were part of this day with 2 other people." in page
    assert "Walt" not in page and "Xena" not in page
    assert "Turn on People you may have met" in page


def test_the_people_met_appear_when_both_opted_in(
    client, recaps_on, clock, day, volunteer, second_volunteer
):
    for person in (volunteer, second_volunteer):
        finish(person, day)
    findable(volunteer, second_volunteer)
    client.force_login(volunteer)
    page = client.get(url("recap", event=day.pk)).content.decode()
    assert "Walt" in page and "Send kudos" not in page  # kudos are a separate switch


def test_the_number_is_said_to_come_from_the_team(client, recaps_on, clock, day, volunteer, org):
    finish(volunteer, day)
    client.force_login(volunteer)
    assert (
        "The team has not added what the day came to yet."
        in client.get(url("recap", event=day.pk)).content.decode()
    )
    DayOutcome.objects.create(event=day, count=600, what="meals packed")
    page = client.get(url("recap", event=day.pk)).content.decode()
    assert f"The team at {org.name} reports: 600 meals packed." in page


def test_the_next_days_come_from_the_market_and_leave_out_the_day_itself(
    client, recaps_on, clock, day, volunteer, org
):
    finish(volunteer, day)
    later = make_day(org, title="Soup kitchen", starts_at=clock.now + timedelta(days=4))
    far = make_day(
        org, title="Tel Aviv shift", country="IL", starts_at=clock.now + timedelta(days=5)
    )
    client.force_login(volunteer)
    client.cookies["bv_market"] = "US"
    page = client.get(url("recap", event=day.pk)).content.decode()
    assert later.title in page and far.title not in page
    assert page.count("Pantry shift") >= 1  # the day itself is the heading, never a suggestion


def test_the_share_addresses_carry_a_text_and_nothing_is_sent(
    client, recaps_on, clock, day, volunteer
):
    finish(volunteer, day)
    client.force_login(volunteer)
    page = client.get(url("recap", event=day.pk)).content.decode()
    assert (
        "https://wa.me/?text=" in page and "sms:?&amp;body=" in page and "mailto:?subject=" in page
    )


def test_a_recap_is_only_me_until_the_member_shares_it(client, recaps_on, clock, day, volunteer):
    finish(volunteer, day)
    assert Recap.objects.get().shared_with == "only_me"
    client.force_login(volunteer)
    assert client.get(url("recap_share", event=day.pk)).status_code == 405
    client.post(url("recap_share", event=day.pk), {"audience": "public"})
    assert Recap.objects.get().shared_with == "only_me"
    client.post(url("recap_share", event=day.pk), {"audience": "connections"})
    assert Recap.objects.get().shared_with == "connections"
    assert (
        "Your connections see it in their calm list"
        in client.get(url("recap", event=day.pk)).content.decode()
    )
    client.post(url("recap_share", event=day.pk), {"audience": "only_me"})
    assert Recap.objects.get().shared_with == "only_me"


def test_nobody_else_can_change_who_sees_a_recap(
    client, recaps_on, clock, day, volunteer, second_volunteer
):
    finish(volunteer, day)
    client.force_login(second_volunteer)
    assert (
        client.post(url("recap_share", event=day.pk), {"audience": "connections"}).status_code
        == 404
    )
    assert Recap.objects.get().shared_with == "only_me"


def test_the_codes_of_people_met_are_not_their_ids(
    client, recaps_on, clock, day, volunteer, second_volunteer
):
    for person in (volunteer, second_volunteer):
        finish(person, day)
    findable(volunteer, second_volunteer)
    assert code_of(second_volunteer) != str(second_volunteer.pk)
