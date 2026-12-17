"""Plain-link paging (BV-REW2): a bad page number is page 1, a page past the end is the last, every item lands on exactly one page and the links keep the other query values."""

from apps.core import paging


def test_a_page_number_that_is_not_a_positive_whole_number_is_page_one():
    for raw in (None, "", "0", "-2", "abc", "1.5", "99999999999", "\u00b2", "\u0663", "9" * 5000):
        assert paging.clean_page(raw) == 1
    assert paging.clean_page("3") == 3


def test_every_item_is_on_exactly_one_page():
    seen = []
    for number in range(1, 5):
        seen += paging.paginate(range(10), str(number), 3).items
    assert seen == list(range(10))


def test_a_page_past_the_end_is_the_last_page():
    pager = paging.paginate(range(10), "99", 4)
    assert (pager.page, pager.pages, pager.items) == (3, 3, (8, 9))
    assert pager.next == "" and pager.previous


def test_links_keep_the_filter_and_the_fragment_and_always_name_the_page():
    pager = paging.paginate(range(10), "2", 4, {"show": "unlocked"}, "unlocked")
    assert pager.previous == "?show=unlocked&page=1#unlocked"
    assert pager.next == "?show=unlocked&page=3#unlocked"


def test_a_single_page_is_not_paged():
    pager = paging.paginate([], None, 4)
    assert (pager.pages, pager.total, pager.paged) == (1, 0, False)


def test_the_page_that_holds_an_item():
    assert [paging.page_of(i, 4) for i in (0, 3, 4, 15)] == [1, 1, 2, 4]
