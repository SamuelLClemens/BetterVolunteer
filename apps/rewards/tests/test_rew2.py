"""The Rewards page kept short (BV-REW2): the next three levels come first, the unlocked benefits are in pages of four behind one fold, the rest of the locked ones are folded, and every level stays reachable."""

import re

import pytest
from django.urls import reverse

from apps.levels import ladder
from apps.rewards import catalog, services

PAGE = "/en/rewards/"
LEVEL_16 = next(level.minutes for level in ladder.all_levels() if level.number == 16) // 60


def numbers(chunk):
    return [int(n) for n in re.findall(r'<li class="reward is-\w+ level-(\d+)"', chunk)]


def parts(html):
    """The cards before the unlocked fold (open and in the locked fold) and those inside the unlocked fold."""
    fold = html.index('id="unlocked"')
    return html[:fold], html[fold:]


@pytest.fixture
def sixteen(member_with):
    return member_with(LEVEL_16)


def test_the_next_three_levels_come_first_in_the_open(sixteen, client):
    html = client.get(PAGE).content.decode()
    before, _unlocked = parts(html)
    opened = before[: before.index('class="reward-fold"')]
    assert numbers(opened) == [17, 18, 19]
    assert re.findall(r'<li class="reward is-(\w+) level-1[789]"', opened) == [
        "next",
        "locked",
        "locked",
    ]
    assert 'id="soon"' in opened


def test_the_locked_levels_after_them_are_folded_but_still_there(sixteen, client):
    html = client.get(PAGE).content.decode()
    before, _unlocked = parts(html)
    folded = before[before.index('class="reward-fold"') :]
    assert numbers(folded) == [20]
    assert "Show 1 more locked reward" in folded


def test_the_unlocked_ones_are_in_pages_of_four_newest_first_behind_a_fold(sixteen, client):
    html = client.get(PAGE).content.decode()
    _before, unlocked = parts(html)
    assert numbers(unlocked) == [16, 15, 14, 13]
    assert "Show your 16 unlocked rewards" in unlocked
    assert 'id="unlocked"' in html and "open>" not in html.split('id="unlocked"')[1][:60]
    assert 'rel="next"' in unlocked and 'rel="prev"' not in unlocked
    assert "Page 1 of 4" in unlocked


def test_every_level_can_be_reached_through_the_pages(sixteen, client):
    seen = set()
    for page in range(1, services.overview(sixteen).pager.pages + 1):
        html = client.get(f"{PAGE}?page={page}").content.decode()
        before, unlocked = parts(html)
        seen |= set(numbers(before)) | set(numbers(unlocked))
    assert seen == set(range(1, len(catalog.all_tiers()) + 1))


def test_asking_for_a_page_opens_the_fold_and_a_bad_page_is_page_one(sixteen, client):
    second = client.get(f"{PAGE}?page=2").content.decode()
    assert re.search(r'id="unlocked"[^>]* open>', second)
    assert numbers(parts(second)[1]) == [12, 11, 10, 9]
    last = client.get(f"{PAGE}?page=99").content.decode()
    assert numbers(parts(last)[1]) == [4, 3, 2, 1]
    junk = client.get(f"{PAGE}?page=x").content.decode()
    assert numbers(parts(junk)[1]) == [16, 15, 14, 13]


def test_saving_a_choice_returns_to_the_page_that_holds_the_card(sixteen, client):
    response = client.post(reverse("rewards:choose", args=[5]), {"choice": "claim"})
    assert response.url == f"{reverse('rewards:mine')}?page=3#level-5"
    page = client.get(response.url).content.decode()
    assert 'id="level-5"' in page and "You will claim this benefit" in page


def test_the_unlocked_filter_opens_the_fold_and_the_locked_filter_has_none(sixteen, client):
    unlocked = client.get(f"{PAGE}?show=unlocked").content.decode()
    assert re.search(r'id="unlocked"[^>]* open>', unlocked)
    assert "?show=unlocked&amp;page=2#unlocked" in unlocked
    locked = client.get(f"{PAGE}?show=locked").content.decode()
    assert 'id="unlocked"' not in locked and numbers(locked) == [17, 18, 19, 20]


def test_a_member_with_nothing_unlocked_has_no_fold(member_with, client):
    member_with(0)
    html = client.get(PAGE).content.decode()
    assert 'id="unlocked"' not in html and numbers(html)[:3] == [1, 2, 3]


def test_a_strange_page_number_never_breaks_the_page(sixteen, client):
    for raw in ("²", "٣", "9" * 5000, "-1", "0", " 2 "):
        assert client.get(PAGE, {"page": raw}).status_code == 200


def test_the_offers_line_is_in_the_open_not_in_the_fold(member_with, client):
    member_with(0)
    html = client.get(PAGE).content.decode()
    line = html.index("Businesses have not listed any benefits yet")
    assert html.rindex("<details", 0, line) < html.rindex("</details>", 0, line)
