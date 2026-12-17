"""The base discount and Active status on the Rewards page (G2): the same 5% for every Active member at every level, "Not active" with the way back for a lapsed member, and each tier showing its benefit and pool access."""

from apps.levels.tests.test_active import EIGHT, log

from .conftest import give_hours

PAGE = "/en/rewards/"


def test_an_active_member_sees_the_base_discount_and_that_they_are_active(member_with, client):
    member_with(40)
    html = client.get(PAGE).content.decode()
    base = html.split('id="summary-title"')[1].split('id="rewards"')[0]
    assert "<bdi>5%</bdi> off at participating businesses" in base
    assert "You are Active: you have at least 8 verified hours in the last 365 days" in base
    assert "Find a volunteer day" not in html and "chip-idle" not in html


def test_a_lapsed_member_keeps_their_tiers_but_is_not_active(member_with, client, volunteer, org):
    member_with(0)
    give_hours(volunteer, org, 80, first_day=500)  # level 5, long ago
    log(volunteer, org, 120, days_ago=10)
    html = client.get(PAGE).content.decode()
    assert '<span class="chip chip-idle"><bdi>6 h</bdi> to Active</span>' in html
    assert (
        "You become Active with 8 verified hours in the last 365 days: <bdi>6 h</bdi> more to go."
        in html
    )
    assert html.count("Find a volunteer day") == 1  # one primary action
    assert (
        html.count('class="reward is-unlocked') == 4
    )  # the first page of four; the level is never lost
    assert "Show your 5 unlocked rewards" in html


def test_a_new_member_has_one_way_to_start_and_the_base_discount_shown(member_with, client):
    member_with(0)
    html = client.get(PAGE).content.decode()
    assert html.count("Find a volunteer day") == 1
    assert "<bdi>8 h</bdi> to Active" in html and "<bdi>5%</bdi> off at participating" in html


def test_the_base_discount_is_the_same_at_the_top_level_and_no_tier_has_its_own_percent(
    member_with, client
):
    member_with(2080)  # level 20, every tier unlocked
    html = client.get(PAGE).content.decode()
    assert html.count("<bdi>5%</bdi> off at participating businesses") == 1
    assert "% off" not in html.replace("<bdi>5%</bdi> off", "")


def test_each_tier_lists_its_benefit_and_pool_access_in_words(member_with, client):
    member_with(220)  # level 8
    html = client.get(PAGE, {"page": 2}).content.decode()
    card = html.split('id="level-4"')[1].split('<li class="reward')[0]
    assert "See new offers <bdi>6 h</bdi> before other members" in card
    assert "A meal or a service" in card and "A small reward from a participating business" in card
    assert "Up to 2 claims a month" in card
    gift = client.get(PAGE).content.decode().split('id="level-8"')[1].split('<li class="reward')[0]
    assert "Gift card" in gift and "A small reward from one participating business" in gift
    assert "$" not in gift and "per hour" not in gift  # a kind and a band, never an amount


def test_each_member_sees_only_their_own_status(client, volunteer, second_volunteer, org):
    give_hours(volunteer, org, 12)
    client.force_login(second_volunteer)
    assert "to Active" in client.get(PAGE).content.decode()
    client.force_login(volunteer)
    assert "to Active" not in client.get(PAGE).content.decode()


def test_a_visitor_is_still_sent_to_log_in(client):
    assert client.get(PAGE).status_code == 302
    assert EIGHT == 480
