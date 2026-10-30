"""The Rewards page: a visitor is sent to log in, a new member sees every card locked, an unlocked card links to the member card, the filters are plain links, the page shows only its own member and uses a bounded number of queries."""

import re

from django.urls import reverse

from apps.rewards import catalog

from .conftest import give_hours

PAGE = "/en/rewards/"
TOTAL = len(catalog.all_tiers())


def cards(html):
    """The reward cards as (state, level number) in page order."""
    return re.findall(r'<li class="reward is-(\w+) level-(\d+)"', html)


def test_a_visitor_is_sent_to_log_in_and_back(client):
    response = client.get(PAGE)
    assert response.status_code == 302
    assert response.url == "/en/login/?next=/en/rewards/"


def test_a_new_member_sees_every_card_locked_and_how_to_earn_the_first_level(member_with, client):
    member_with(0)
    html = client.get(PAGE).content.decode()
    assert [state for state, _level in cards(html)] == ["next"] + ["locked"] * (TOTAL - 1)
    assert "Show your member card at a participating business" not in html
    assert 'aria-label="Locked: reach Apple, level 1"' in html and "Reach Apple" in html
    assert "Earn your first level: <bdi>8 h</bdi> more of verified volunteering" in html
    assert 'href="/en/events/"' in html or "Find a volunteer day" in html
    assert "Next to unlock" in html and "<progress" in html


def test_every_locked_card_has_a_lock_in_text_and_in_its_label(member_with, client):
    member_with(80)  # level 6
    html = client.get(PAGE).content.decode()
    locked = [chunk for chunk in html.split('<li class="reward is-')[1:] if chunk[:6] != "unlock"]
    assert len(locked) == TOTAL - 3
    for chunk in locked:
        assert re.search(r'role="img" aria-label="Locked: reach [\w ]+, level \d+"', chunk)
        assert 'aria-hidden="true">Locked</span>' in chunk and "reward-lock" in chunk
        assert "still to go" in chunk and "Reach " in chunk


def test_a_member_at_exactly_eight_hours_has_the_first_card_unlocked(member_with, client):
    member_with(8)
    html = client.get(PAGE).content.decode()
    assert cards(html)[:2] == [("unlocked", "1"), ("next", "3")]
    assert "Apple reward" in html and "Unlocked" in html
    assert (
        'href="/en/card/"' in html and "Show your member card at a participating business" in html
    )
    assert "Pool claims a month: 1" in html and "Pool offers up to the small size band" in html
    assert "before other members" not in html.split('id="reward-1"')[1].split("</li>")[0]


def test_just_under_eight_hours_is_still_locked(member_with, client):
    member_with(7.9)
    html = client.get(PAGE).content.decode()
    assert cards(html)[0] == ("next", "1") and "Apple reward" not in html
    assert "<bdi>6 min</bdi> still to go" in html


def test_a_member_in_the_middle_sees_hours_still_to_go_for_themselves(member_with, client):
    member_with(80)  # level 6, Date
    html = client.get(PAGE).content.decode()
    assert [(s, n) for s, n in cards(html)][:5] == [
        ("unlocked", "1"),
        ("unlocked", "3"),
        ("unlocked", "5"),
        ("next", "7"),
        ("locked", "9"),
    ]
    assert "<bdi>25 h</bdi> still to go" in html  # level 7 needs 105 h, the member has 80 h
    assert "Reach Dragon fruit" in html and "<bdi>80 h</bdi>" in html
    assert 'value="44"' in html  # the next card's progress bar


def test_the_top_member_has_everything_unlocked(member_with, client):
    member_with(2080)
    html = client.get(PAGE).content.decode()
    assert {state for state, _level in cards(html)} == {"unlocked"} and len(cards(html)) == TOTAL
    assert "Locked:" not in html and "Next to unlock" not in html
    assert "You have unlocked every reward" in html
    assert (
        "Pool claims a month: 5" in html
        and "Pool offers open <bdi>72 h</bdi> before other members" in html
    )
    assert "Pool offers up to the large size band" in html
    assert "Gift card funded by several businesses together, large size band" in html


def test_the_filters_are_plain_links_with_a_query_string(member_with, client):
    member_with(80)
    html = client.get(PAGE).content.decode()
    for name in ("all", "unlocked", "locked"):
        assert f'href="{PAGE}?show={name}#rewards"' in html
    assert (
        'aria-current="page">All (12)' in html and "Unlocked (3)" in html and "Locked (9)" in html
    )
    unlocked = client.get(PAGE, {"show": "unlocked"}).content.decode()
    assert [state for state, _level in cards(unlocked)] == ["unlocked"] * 3
    assert 'aria-current="page">Unlocked (3)' in unlocked
    locked = client.get(PAGE, {"show": "locked"}).content.decode()
    assert [state for state, _level in cards(locked)] == ["next"] + ["locked"] * (TOTAL - 4)
    assert (
        client.get(PAGE, {"show": "nonsense"}).content.decode().count('<li class="reward ') == TOTAL
    )


def test_an_empty_filter_names_the_next_step(member_with, client):
    member_with(0)
    html = client.get(PAGE, {"show": "unlocked"}).content.decode()
    assert not cards(html) and "Nothing unlocked yet" in html and "Show all rewards" in html


def test_the_last_card_leads_to_perks_near_me_and_nothing_is_a_dead_button(member_with, client):
    member_with(40)
    html = client.get(PAGE).content.decode()
    assert "See Perks near me" in html and reverse("rewards:perks") in html
    assert "<button" not in html.split('id="rewards-title"')[1] and "Redeem" not in html
    assert "No business has joined yet" not in html  # a business may have pledged since (G3)


def test_each_member_sees_only_their_own_standing(client, volunteer, second_volunteer, org):
    give_hours(volunteer, org, 80)
    client.force_login(second_volunteer)
    assert cards(client.get(PAGE).content.decode())[0] == ("next", "1")
    client.force_login(volunteer)
    assert cards(client.get(PAGE).content.decode())[0] == ("unlocked", "1")


def test_the_page_uses_no_inline_style_or_script(member_with, client):
    member_with(80)
    html = client.get(PAGE).content.decode()
    assert " style=" not in html and "<script>" not in html and " onclick=" not in html


def test_the_member_navigation_and_home_button_appear_by_themselves(member_with, client):
    member_with(40)
    assert 'href="/en/rewards/"' in client.get("/en/calendar/").content.decode()
    home = client.get("/en/home/").content.decode()
    assert 'class="btn btn-yellow" href="/en/rewards/"' in home


def test_the_hebrew_page_renders_right_to_left(member_with, client):
    member_with(80)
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
