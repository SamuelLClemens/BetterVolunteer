"""What company volunteering adds to a business's public page: each part only while its own switch is on, the counts only for the team, the public figures only from 10 people, nothing for a nonprofit, and no name anywhere."""

import pytest
from django.urls import reverse

from apps.company import grants, page
from apps.company.models import Grant, Policy
from apps.orgs.models import Membership

from .conftest import put_hours

pytestmark = pytest.mark.django_db


def page_of(client, business, who=None):
    if who is not None:
        client.force_login(who)
    return client.get(reverse("orgs:page", kwargs={"org": business.slug})).content.decode()


def test_every_part_is_absent_while_every_switch_is_off(client, shop, domain, colleagues, org):
    for who in colleagues(shop, 12):
        put_hours(who, org, 120)
    html = page_of(client, shop)
    for words in (
        "Volunteer grant",
        "Our team volunteers",
        "Join the team",
        "Your company's volunteering",
        "Work at ",
    ):
        assert words not in html


def test_nothing_is_even_counted_while_every_switch_is_off(
    shop, shop_owner, django_assert_num_queries
):
    with django_assert_num_queries(0):
        assert page.sections(shop, "owner", shop_owner) is None


def test_a_visitor_is_invited_to_log_in_to_join(client, shop, domain, company_switch, english):
    company_switch(join_enabled=True)
    html = page_of(client, shop)
    assert "Work at Corner Shop?" in html and "Log in to join the team" in html


def test_a_member_is_invited_and_a_colleague_is_sent_to_their_page(
    client, shop, domain, volunteer, colleagues, company_switch, english
):
    company_switch(join_enabled=True)
    assert "Join the team" in page_of(
        client, shop, volunteer
    ) and "Open your team page" not in page_of(client, shop)
    (who,) = colleagues(shop, 1)
    html = page_of(client, shop, who)
    assert "Open your team page" in html and "You are on this business" in html


def test_a_member_of_another_team_is_not_invited(
    client, shop, second_shop, domain, colleagues, company_switch
):
    company_switch(join_enabled=True)
    (who,) = colleagues(second_shop, 1)
    assert "Work at Corner Shop?" not in page_of(client, shop, who)


def test_no_invitation_without_a_checked_domain(client, shop, volunteer, company_switch):
    company_switch(join_enabled=True)
    assert "Work at " not in page_of(client, shop, volunteer)


def test_the_pledge_shows_to_everyone_while_it_is_live(
    client, shop, shop_owner, company_switch, english
):
    company_switch(grants_enabled=True)
    assert "Volunteer grant" not in page_of(client, shop)
    grants.pledge(shop_owner, shop, "15")
    html = page_of(client, shop)
    assert "pledges $15 for each verified hour" in html
    assert "Better Volunteer does not handle the money" in html
    grants.end(shop_owner, shop)
    assert "Volunteer grant" not in page_of(client, shop)


def test_the_pledge_stays_hidden_while_its_switch_is_off(client, shop, shop_owner):
    Grant.objects.create(business=shop, per_hour=1500, currency="USD", started_on="2026-01-01")
    assert "Volunteer grant" not in page_of(client, shop)


def test_public_figures_need_ten_colleagues(client, shop, org, colleagues, company_switch, english):
    company_switch(public_enabled=True)
    team = colleagues(shop, 9)
    for who in team:
        put_hours(who, org, 120)
    assert "Our team volunteers" not in page_of(client, shop)
    put_hours(colleagues(shop, 1)[0], org, 120)
    html = page_of(client, shop)
    assert "Our team volunteers" in html
    assert (
        "10 colleagues volunteered 20 verified hours" in html and "They helped 1 nonprofit." in html
    )
    assert not any(who.display_name in html for who in team)


def test_the_team_reads_its_counts_and_nobody_else_does(
    client, shop, org, colleagues, shop_owner, staff_user, stranger, company_switch, english
):
    company_switch(team_enabled=True)
    for who in colleagues(shop, 10):
        put_hours(who, org, 120)
    html = page_of(
        client, shop, shop_owner
    )  # the owner (items 173b and 179b: owner and admin only)
    assert "Your company's volunteering" in html and "Only your team sees this" in html
    assert "Download these figures (CSV)" in html and "Set up your team" in html
    client.logout()
    for outsider in (
        None,
        stranger,
        colleagues(shop, 1)[0],
        staff_user,
    ):  # a visitor, a stranger, a colleague, staff
        assert "Your company's volunteering" not in page_of(client, shop, outsider)


def test_a_hidden_figure_reads_fewer_than_ten_and_never_a_number(
    client, shop, org, colleagues, shop_owner, company_switch, english
):
    company_switch(team_enabled=True)
    for who in colleagues(shop, 4):
        put_hours(who, org, 120)
    html = page_of(client, shop, shop_owner)
    assert "Fewer than 10" in html and "<dd>8</dd>" not in html


def test_the_sections_follow_the_viewers_role_in_the_business(
    shop, shop_owner, stranger, company_switch
):
    company_switch(team_enabled=True, public_enabled=True)
    assert "team" in page.sections(shop, "owner", shop_owner)
    assert page.sections(shop, None, stranger) is None  # nothing public to show yet
    assert Membership.objects.filter(org=shop, user=shop_owner).exists()


def test_a_nonprofits_page_and_an_unapproved_businesss_page_get_none(
    client, org, shop, company_switch
):
    company_switch(join_enabled=True, team_enabled=True, public_enabled=True, grants_enabled=True)
    html = page_of(client, org)
    assert "Our team volunteers" not in html and "Work at " not in html
    shop.status = "pending"
    shop.save()
    assert "Work at " not in page_of(client, shop)


def test_the_paid_hours_show_next_to_the_team_figures(
    client, shop, org, colleagues, shop_owner, company_switch, english
):
    company_switch(team_enabled=True)
    Policy.objects.create(business=shop, vto_hours=16)
    for who in colleagues(shop, 10):
        put_hours(who, org, 60)
    html = page_of(client, shop, shop_owner)
    assert "Paid volunteer hours offered each year" in html and "<dd>16</dd>" in html
