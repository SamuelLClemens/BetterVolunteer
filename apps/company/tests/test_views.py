"""The colleague's pages: ask for a link, open it, press the button, and the team page where hours are counted or not. Each answers 404 while its switch is off and shows nothing to people who are not on the team."""

import re
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.company import grants, teamdays
from apps.company.models import Employee

from .conftest import make_day, put_hours

pytestmark = pytest.mark.django_db
LINK = re.compile(r"(/[a-z]{2}/o/[^/]+/join/[^/\s]+/)")


def url(name, org, **kwargs):
    return reverse(f"company:{name}", kwargs={"org": org.slug, **kwargs})


def test_every_page_answers_404_while_every_switch_is_off(client, shop, volunteer, domain):
    client.force_login(volunteer)
    for name in ("join", "mine"):
        assert client.get(url(name, shop)).status_code == 404
    assert client.get(url("confirm", shop, token="x")).status_code == 404


def test_the_join_page_needs_a_log_in(client, shop, domain, company_switch):
    company_switch(join_enabled=True)
    response = client.get(url("join", shop))
    assert response.status_code == 302 and "login" in response["Location"]


def test_the_join_page_says_what_the_company_sees_and_that_the_address_is_not_kept(
    client, shop, domain, volunteer, company_switch, english
):
    company_switch(join_enabled=True)
    client.force_login(volunteer)
    html = client.get(url("join", shop)).content.decode()
    for words in (
        "What your company sees",
        "@acme.example.com",
        "We do not keep your work email address",
        "Never your name",
    ):
        assert words in html


def test_a_nonprofit_or_an_unapproved_business_has_no_join_page(
    client, org, shop, volunteer, company_switch
):
    company_switch(join_enabled=True)
    client.force_login(volunteer)
    assert client.get(url("join", org)).status_code == 404
    shop.status = "pending"
    shop.save()
    assert client.get(url("join", shop)).status_code == 404


def test_asking_sends_one_email_and_says_a_link_is_on_its_way(
    client, shop, domain, volunteer, company_switch, mailoutbox, english
):
    company_switch(join_enabled=True)
    client.force_login(volunteer)
    response = client.post(url("join", shop), {"address": "vera@acme.example.com"})
    assert "A link is on its way" in response.content.decode()
    assert [m.to for m in mailoutbox] == [["vera@acme.example.com"]]
    assert Employee.objects.count() == 0  # nothing happens until the link is used


def test_a_wrong_address_shows_the_reason_and_sends_nothing(
    client, shop, domain, volunteer, company_switch, mailoutbox, english
):
    company_switch(join_enabled=True)
    client.force_login(volunteer)
    html = client.post(url("join", shop), {"address": "vera@gmail.com"}).content.decode()
    assert "it must end in one of @acme.example.com" in html and 'role="alert"' in html
    assert mailoutbox == []


def test_opening_the_link_changes_nothing_and_the_button_joins(
    client, shop, domain, volunteer, company_switch, mailoutbox, english
):
    company_switch(join_enabled=True)
    client.force_login(volunteer)
    client.post(url("join", shop), {"address": "vera@acme.example.com"})
    link = LINK.search(mailoutbox[0].body).group(1)
    opened = client.get(link)
    assert opened.status_code == 200 and "Join the team" in opened.content.decode()
    assert Employee.objects.count() == 0  # a mail scanner opening the link joins nobody
    response = client.post(link)
    assert response.status_code == 302 and response["Location"] == url("mine", shop)
    assert Employee.objects.get().member == volunteer


def test_a_link_opened_by_another_account_says_so(
    client, shop, domain, volunteer, second_volunteer, company_switch, mailoutbox, english
):
    company_switch(join_enabled=True)
    client.force_login(volunteer)
    client.post(url("join", shop), {"address": "vera@acme.example.com"})
    link = LINK.search(mailoutbox[0].body).group(1)
    client.force_login(second_volunteer)
    html = client.post(link).content.decode()
    assert "made for another account" in html and Employee.objects.count() == 0


def test_a_colleague_asking_again_goes_to_their_page(
    client, shop, domain, colleagues, company_switch
):
    company_switch(join_enabled=True)
    (who,) = colleagues(shop, 1)
    client.force_login(who)
    assert client.get(url("join", shop))["Location"] == url("mine", shop)


def test_the_team_page_counts_hours_only_when_ticked_and_stops_when_unticked(
    client, shop, colleagues, company_switch, english
):
    company_switch(team_enabled=True)
    (who,) = colleagues(shop, 1, counting_days=None)
    client.force_login(who)
    html = client.get(url("mine", shop)).content.decode()
    assert (
        "Count my verified hours in my company" in html
        and "checked" not in html.split("Count my")[0][-80:]
    )
    client.post(url("mine", shop), {"action": "count", "counting": "on"})
    assert Employee.objects.get().counting_since == timezone.localdate()
    assert "Counting since" in client.get(url("mine", shop)).content.decode()
    client.post(url("mine", shop), {"action": "count"})  # the box left empty
    assert Employee.objects.get().counting_since is None


def test_leaving_deletes_the_place(client, shop, colleagues, company_switch):
    company_switch(join_enabled=True)
    (who,) = colleagues(shop, 1)
    client.force_login(who)
    response = client.post(url("mine", shop), {"action": "leave"})
    assert response.status_code == 302 and Employee.objects.count() == 0


def test_with_only_the_join_switch_there_is_nothing_to_count(
    client, shop, colleagues, company_switch
):
    company_switch(join_enabled=True)
    (who,) = colleagues(shop, 1, counting_days=None)
    client.force_login(who)
    html = client.get(url("mine", shop)).content.decode()
    assert "Count my verified hours" not in html and "Leave the team" in html


def test_people_off_the_team_get_404_on_the_team_page(
    client, shop, second_shop, volunteer, colleagues, company_switch
):
    company_switch(join_enabled=True, team_enabled=True)
    client.force_login(volunteer)
    assert client.get(url("mine", shop)).status_code == 404
    (other,) = colleagues(second_shop, 1)
    client.force_login(other)
    assert client.get(url("mine", shop)).status_code == 404  # a colleague of another business
    client.logout()
    assert client.get(url("mine", shop)).status_code == 302


def test_a_colleague_sees_their_own_hours_and_pledge_never_another_colleagues(
    client, shop, shop_owner, org, colleagues, company_switch, english
):
    company_switch(team_enabled=True, grants_enabled=True)
    row = grants.pledge(shop_owner, shop, "10")
    type(row).objects.filter(pk=row.pk).update(started_on=timezone.localdate() - timedelta(days=60))
    first, second = colleagues(shop, 2)
    put_hours(first, org, 150, days_ago=2)
    put_hours(second, org, 60, days_ago=2)
    client.force_login(first)
    html = client.get(url("mine", shop)).content.decode()
    assert "2 h 30 min" in html and "$25" in html and "pledges $10" in html
    assert second.display_name not in html and "1 h" not in html.split("Hours counted")[1][:80]


def test_the_team_page_lists_accepted_days_and_challenges(
    client, shop, shop_owner, org, owner, colleagues, company_switch, english
):
    company_switch(team_enabled=True, team_days_enabled=True)
    row = teamdays.propose(shop_owner, shop, make_day(org, title="Weeding").pk, 6)
    teamdays.decide(owner, org, row.pk, True)
    (who,) = colleagues(shop, 1)
    client.force_login(who)
    html = client.get(url("mine", shop)).content.decode()
    assert "Team days" in html and "Weeding" in html and "City Shelter" in html
