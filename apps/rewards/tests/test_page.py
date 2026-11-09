"""The Rewards page: a visitor is sent to log in, Donate your benefits comes first, a new member sees every card locked, an unlocked card offers Claim and Donate, the locked ones after the next are folded behind one control, the page shows only its own member and uses a bounded number of queries."""

import re

from django.urls import reverse

from apps.rewards import catalog

from .conftest import give_hours

PAGE = "/en/rewards/"
TOTAL = len(catalog.all_tiers())


def cards(html):
    """The level cards as (state, level number) in page order."""
    return re.findall(r'<li class="reward is-(\w+) level-(\d+)(?: reveal)?"', html)


def test_a_visitor_is_sent_to_log_in_and_back(client):
    response = client.get(PAGE)
    assert response.status_code == 302
    assert response.url == "/en/login/?next=/en/rewards/"


def test_donate_your_benefits_is_the_first_thing_on_the_page(member_with, client):
    member_with(0)
    html = client.get(PAGE).content.decode()
    assert html.index('id="donate-title"') < html.index('id="summary-title"')
    assert html.index('id="donate-title"') < html.index('id="rewards-title"')
    assert "Donate your benefits" in html and "Turn on Donate my benefits" in html
    assert "no cash value" in html and "no tax receipt" in html


def test_a_new_member_sees_every_card_locked_and_how_to_earn_the_first_level(member_with, client):
    member_with(0)
    html = client.get(PAGE).content.decode()
    assert [state for state, _level in cards(html)] == ["next"] + ["locked"] * (TOTAL - 1)
    assert 'aria-label="Locked: reach Apple, level 1"' in html
    assert "Earn your first level: <bdi>8 h</bdi> more of verified volunteering" in html
    assert "Find a volunteer day" in html
    assert "Next to unlock" in html and "<progress" in html
    assert 'name="choice"' not in html  # nothing unlocked, so no Claim or Donate button yet
    assert "You are here: <bdi>0 h</bdi> verified" in html


def test_every_locked_card_has_a_lock_in_text_and_in_its_label(member_with, client):
    member_with(100)  # level 5
    html = client.get(PAGE).content.decode()
    locked = [chunk for chunk in html.split('<li class="reward is-')[1:] if chunk[:6] != "unlock"]
    assert len(locked) == TOTAL - 5
    for chunk in locked:
        assert re.search(r'role="img" aria-label="Locked: reach [\w ]+, level \d+"', chunk)
        assert 'aria-hidden="true">Locked</span>' in chunk and "reward-lock" in chunk
        assert "still to go" in chunk and 'name="choice"' not in chunk


def test_a_member_at_exactly_eight_hours_has_the_first_card_unlocked_with_two_buttons(
    member_with, client
):
    member_with(8)
    html = client.get(PAGE).content.decode()
    assert cards(html)[:2] == [("unlocked", "1"), ("next", "2")]
    first = html.split('id="level-1"')[1].split('<li class="reward')[0]
    assert "Discount on a purchase" in first and "Unlocked" in first
    assert 'action="/en/rewards/choose/1/"' in first
    assert first.count('name="choice"') == 2
    assert first.index("Donate benefit") < first.index("Claim benefit")  # donating comes first
    assert "Nothing chosen yet." in first
    assert "Up to 1 claim a month" in first and "before other members" not in first


def test_just_under_eight_hours_is_still_locked(member_with, client):
    member_with(7.9)
    html = client.get(PAGE).content.decode()
    assert cards(html)[0] == ("next", "1") and 'class="reward is-unlocked' not in html
    assert "<bdi>6 min</bdi> still to go" in html


def test_a_member_in_the_middle_sees_hours_still_to_go_for_themselves(member_with, client):
    member_with(100)  # level 5, Cherry
    html = client.get(PAGE).content.decode()
    assert cards(html)[:7] == [
        ("unlocked", "1"),
        ("unlocked", "2"),
        ("unlocked", "3"),
        ("unlocked", "4"),
        ("unlocked", "5"),
        ("next", "6"),
        ("locked", "7"),
    ]
    assert "<bdi>20 h</bdi> still to go" in html  # level 6 needs 120 h, the member has 100 h
    assert "Reach Coconut" not in html and 'aria-label="Locked: reach Coconut, level 6"' in html
    assert 'value="50"' in html  # the next card's progress bar
    assert "You are here: <bdi>100 h</bdi> verified" in html


def test_the_top_member_has_everything_unlocked(member_with, client):
    member_with(2080)
    html = client.get(PAGE).content.decode()
    assert {state for state, _level in cards(html)} == {"unlocked"} and len(cards(html)) == TOTAL
    assert "Locked:" not in html and "Next to unlock" not in html
    assert "You have unlocked every reward" in html
    assert (
        "Up to 5 claims a month" in html
        and "See new offers <bdi>72 h</bdi> before other members" in html
    )
    assert "A large reward, funded by several businesses together" in html
    assert "reward-fold" not in html  # nothing is locked, so there is nothing to fold
    assert html.count('name="choice"') == 2 * TOTAL


def test_the_locked_rewards_after_the_next_are_folded_behind_one_control(member_with, client):
    member_with(100)  # five unlocked
    html = client.get(PAGE).content.decode()
    shown, folded = html.split('<details class="reward-fold">')
    assert html.count('<details class="reward-fold">') == 1
    assert "reward-filters" not in html and "?show=" not in html
    assert [state for state, _level in cards(shown)] == ["unlocked"] * 5 + ["next"]
    assert [state for state, _level in cards(folded)] == ["locked"] * (TOTAL - 6)
    assert f"Show {TOTAL - 6} more locked rewards" in folded and "Hide the locked rewards" in folded
    assert "You are here" in shown and "You are here" not in folded


def test_a_new_member_sees_the_first_reward_open_and_the_rest_folded(member_with, client):
    member_with(0)
    shown, folded = client.get(PAGE).content.decode().split('<details class="reward-fold">')
    assert [state for state, _level in cards(shown)] == ["next"]
    assert f"Show {TOTAL - 1} more locked rewards" in folded


def test_one_locked_reward_left_says_so_in_the_singular(member_with, client):
    member_with(catalog.all_tiers()[17].level.minutes // 60)  # level 18 open, 19 next, 20 locked
    html = client.get(PAGE).content.decode()
    assert "Show 1 more locked reward<" in html and "1 more locked rewards" not in html


def test_old_filter_links_still_work(member_with, client):
    member_with(100)
    unlocked = client.get(PAGE, {"show": "unlocked"}).content.decode()
    assert [state for state, _level in cards(unlocked)] == ["unlocked"] * 5
    assert "reward-fold" not in unlocked
    locked = client.get(PAGE, {"show": "locked"}).content.decode()
    assert [state for state, _level in cards(locked)] == ["next"] + ["locked"] * (TOTAL - 6)
    assert (
        client.get(PAGE, {"show": "nonsense"}).content.decode().count('class="reward is-') == TOTAL
    )


def test_the_page_uses_no_internal_terms(member_with, client):
    member_with(100)
    html = client.get(PAGE).content.decode().lower()
    for term in ("size band", "pool offers", "pool claims", "pool access"):
        assert term not in html, term


def test_an_empty_filter_names_the_next_step(member_with, client):
    member_with(0)
    html = client.get(PAGE, {"show": "unlocked"}).content.decode()
    assert not cards(html) and "Nothing unlocked yet" in html and "Show all rewards" in html
    assert html.count("Find a volunteer day") >= 2  # the base card and the empty state


def test_the_base_card_leads_to_perks_near_me(member_with, client):
    member_with(40)
    html = client.get(PAGE).content.decode()
    assert "See Perks near me" in html and reverse("rewards:perks") in html
    assert "Redeem" not in html
    assert "No business has joined yet" not in html  # a business may have pledged since (G3)


def test_each_member_sees_only_their_own_standing(client, volunteer, second_volunteer, org):
    give_hours(volunteer, org, 100)
    client.force_login(second_volunteer)
    assert cards(client.get(PAGE).content.decode())[0] == ("next", "1")
    client.force_login(volunteer)
    assert cards(client.get(PAGE).content.decode())[0] == ("unlocked", "1")


def test_the_page_uses_no_inline_style_or_script(member_with, client):
    member_with(100)
    html = client.get(PAGE).content.decode()
    assert " style=" not in html and "<script>" not in html and " onclick=" not in html


def test_the_member_navigation_and_home_button_appear_by_themselves(member_with, client):
    member_with(40)
    assert 'href="/en/rewards/"' in client.get("/en/calendar/").content.decode()
    home = client.get("/en/home/").content.decode()
    assert 'class="btn btn-yellow" href="/en/rewards/"' in home


def test_the_hebrew_page_renders_right_to_left(member_with, client):
    member_with(100)
    response = client.get("/he/rewards/")
    html = response.content.decode()
    assert response.status_code == 200 and 'dir="rtl"' in html
    assert "הנחה בעסקים משתתפים" in html and "נעול" in html  # the sentences translate whole


def test_query_count_is_bounded(member_with, client, django_assert_max_num_queries):
    member_with(780)
    with django_assert_max_num_queries(12):
        assert client.get(PAGE).status_code == 200
    with django_assert_max_num_queries(12):
        assert client.get(PAGE, {"show": "locked"}).status_code == 200
