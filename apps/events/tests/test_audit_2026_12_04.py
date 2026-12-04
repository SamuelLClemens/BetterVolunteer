"""Audit of 2026-12-04: a country's "today" is read on its own clock, a day that ends at midnight reads 00:00, and a link in the calendar feed cannot start a new line."""

from datetime import UTC, date, datetime, time
from unittest import mock

from apps.core import markets
from apps.events.calview.items import Item
from apps.events.ics import link


def _at(moment):
    return mock.patch("apps.core.markets.timezone.now", return_value=moment)


def test_today_is_the_countrys_own_day_not_utc():
    # 04:00 UTC on 5 December is the evening of 4 December in the United States and the morning of the 5th in Israel.
    with _at(datetime(2026, 12, 5, 4, 0, tzinfo=UTC)):
        assert markets.today("US") == date(2026, 12, 4)
        assert markets.today("IL") == date(2026, 12, 5)
    # 23:00 UTC on 4 December is already 5 December in Israel.
    with _at(datetime(2026, 12, 4, 23, 0, tzinfo=UTC)):
        assert markets.today("IL") == date(2026, 12, 5)
        assert markets.today("US") == date(2026, 12, 4)


def test_every_market_has_a_clock():
    assert set(markets.MARKETS) <= set(markets.ZONES)


def test_a_day_ending_at_midnight_reads_midnight():
    item = Item("day", "Night shift", date(2026, 12, 4), 22 * 60, 1440, "/x/")
    assert item.end_time == time(0, 0)
    assert Item("day", "Evening", date(2026, 12, 4), 18 * 60, 20 * 60 + 30, "/x/").end_time == time(
        20, 30
    )
    assert Item("obs", "All day", date(2026, 12, 4), None, None, "/x/").end_time is None


def test_a_feed_link_cannot_start_a_new_line():
    dirty = "https://example.org/a\r\nATTENDEE:mailto:x@example.com\tb c"
    clean = link(dirty)
    assert "\r" not in clean and "\n" not in clean and " " not in clean and "\t" not in clean
    assert clean == "https://example.org/aATTENDEE:mailto:x@example.comb" + "c"
    assert link("https://example.org/day?id=1&x=2") == "https://example.org/day?id=1&x=2"
    assert link(None) == ""
