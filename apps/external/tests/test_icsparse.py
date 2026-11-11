"""Reading a calendar file: times and zones, repeats, dropped days, text cleaning, limits."""

from datetime import UTC, datetime, timedelta

from apps.external import icsparse

from .conftest import NOW, feed_text

LIMITS = {"horizon_days": 180, "max_events": 2000, "max_instances": 60}


def read(text, market="US", now=NOW, **limits):
    return icsparse.parse(text, market, now, **{**LIMITS, **limits})


def one(lines, **kw):
    return read(feed_text(lines), **kw)


def test_a_zone_time_becomes_an_instant_and_keeps_its_zone():
    result = one(
        "UID:a1\r\nSUMMARY:Food drive\r\nDTSTART;TZID=America/Chicago:20300310T090000\r\n"
        "DTEND;TZID=America/Chicago:20300310T120000\r\nLOCATION:1 Main St\\, Austin\r\n"
        "URL:https://example.org/day"
    )
    (day,) = result.days
    assert day.starts_at == datetime(
        2030, 3, 10, 14, 0, tzinfo=UTC
    )  # 09:00 CDT (DST began 10 March 2030)
    assert day.ends_at == day.starts_at + timedelta(hours=3)
    assert (day.timezone, day.local_date.isoformat(), day.place) == (
        "America/Chicago",
        "2030-03-10",
        "1 Main St, Austin",
    )
    assert day.url == "https://example.org/day"


def test_a_utc_time_uses_the_calendar_zone_for_its_date_else_the_market():
    text = "UID:a\r\nSUMMARY:Evening\r\nDTSTART:20300310T020000Z"
    (us,) = one(text, market="US").days
    assert (us.timezone, us.local_date.isoformat()) == ("America/New_York", "2030-03-09")
    (il,) = one(text, market="IL").days
    assert (il.timezone, il.local_date.isoformat()) == ("Asia/Jerusalem", "2030-03-10")
    zoned = read(feed_text(text, header="X-WR-TIMEZONE:America/Los_Angeles\r\n"))
    assert zoned.days[0].timezone == "America/Los_Angeles"


def test_a_floating_time_or_an_unknown_zone_is_dropped_never_guessed():
    floating = one("UID:a\r\nSUMMARY:X\r\nDTSTART:20300310T090000")
    unknown = one("UID:b\r\nSUMMARY:X\r\nDTSTART;TZID=Eastern Standard Time:20300310T090000")
    traversal = one("UID:c\r\nSUMMARY:X\r\nDTSTART;TZID=../../etc/passwd:20300310T090000")
    for result in (floating, unknown, traversal):
        assert result.days == [] and result.dropped["no_time"] == 1


def test_an_all_day_date_has_no_clock():
    (day,) = one("UID:a\r\nSUMMARY:Cleanup\r\nDTSTART;VALUE=DATE:20300315").days
    assert day.all_day and day.local_date.isoformat() == "2030-03-15"
    assert day.ends_at - day.starts_at == timedelta(days=1)


def test_past_and_far_future_and_cancelled_days_are_left_out():
    result = read(
        feed_text(
            "UID:p\r\nSUMMARY:Past\r\nDTSTART:20300101T100000Z",
            "UID:f\r\nSUMMARY:Far\r\nDTSTART:20310101T100000Z",
            "UID:c\r\nSUMMARY:Off\r\nSTATUS:CANCELLED\r\nDTSTART:20300310T100000Z",
            "UID:ok\r\nSUMMARY:Fine\r\nDTSTART:20300310T100000Z",
        )
    )
    assert [d.title for d in result.days] == ["Fine"]
    assert result.dropped["cancelled"] == 1


def test_a_weekly_rule_repeats_inside_the_horizon_and_honours_count_and_exdate():
    result = one(
        "UID:w\r\nSUMMARY:Weekly\r\nDTSTART;TZID=America/Chicago:20300305T180000\r\n"
        "DTEND;TZID=America/Chicago:20300305T200000\r\nRRULE:FREQ=WEEKLY;COUNT=4\r\n"
        "EXDATE;TZID=America/Chicago:20300312T180000"
    )
    assert [d.local_date.day for d in result.days] == [5, 19, 26]
    assert len({d.external_id for d in result.days}) == 3


def test_a_rule_we_cannot_expand_drops_the_day_instead_of_guessing():
    for rule in (
        "FREQ=WEEKLY;BYDAY=MO,WE",
        "FREQ=YEARLY",
        "FREQ=MONTHLY;BYMONTHDAY=-1",
        "FREQ=DAILY;BYHOUR=9",
    ):
        result = one(f"UID:r\r\nSUMMARY:R\r\nDTSTART:20300305T180000Z\r\nRRULE:{rule}")
        assert result.days == [] and result.dropped["unsupported_rule"] == 1, rule


def test_a_moved_instance_hides_the_original_and_shows_the_new_time():
    text = feed_text(
        "UID:m\r\nSUMMARY:Series\r\nDTSTART:20300305T180000Z\r\nRRULE:FREQ=WEEKLY;COUNT=2",
        "UID:m\r\nSUMMARY:Series moved\r\nRECURRENCE-ID:20300305T180000Z\r\nDTSTART:20300306T100000Z",
    )
    titles = [(d.title, d.starts_at.day) for d in read(text).days]
    assert titles == [("Series moved", 6), ("Series", 12)]


def test_text_is_plain_short_and_free_of_markup_and_control_characters():
    (day,) = one(
        "UID:t\r\nSUMMARY:<b>Beach</b> &lt;script&gt;alert(1)&lt;/script&gt; clean‮ up\r\n"
        "DTSTART:20300310T100000Z\r\nDESCRIPTION:"
        + "word "
        * 200
        + "\r\nLOCATION:<img src=x onerror=1>Pier\r\n"
        "URL:javascript:alert(1)"
    ).days
    assert day.title == "Beach alert(1) clean up"
    assert "<" not in day.place and day.place == "Pier"
    assert len(day.summary) <= 300 and day.summary.endswith("…")
    assert day.url == ""


def test_urls_must_be_http_without_credentials():
    for bad in (
        "ftp://x.org/a",
        "https://u:p@x.org/a",
        "data:text/html,hi",
        "https://x.org/a b",
        "//x.org",
    ):
        assert icsparse.safe_url(bad) == ""
    assert icsparse.safe_url("http://x.org/a") == "http://x.org/a"


def test_folded_lines_and_nested_alarms_are_read():
    (day,) = one(
        "UID:f\r\nSUMMARY:Long\r\n title\r\nDTSTART:20300310T100000Z\r\nBEGIN:VALARM\r\nSUMMARY:Alarm\r\nEND:VALARM"
    ).days
    assert day.title == "Longtitle"


def test_the_event_count_is_capped():
    events = [f"UID:{i}\r\nSUMMARY:E{i}\r\nDTSTART:20300310T100000Z" for i in range(30)]
    result = read(feed_text(*events), max_events=10)
    assert result.truncated and len(result.days) == 10


def test_garbage_gives_no_days_and_no_error():
    for text in ("", "BEGIN:VCALENDAR", "\x00\xff" * 100, "BEGIN:VEVENT\r\n" * 500, ":" * 5000):
        assert read(text).days == []


def test_a_day_needs_a_title_and_a_start():
    result = read(feed_text("UID:a\r\nDTSTART:20300310T100000Z", "UID:b\r\nSUMMARY:No start"))
    assert result.days == [] and sum(result.dropped.values()) == 2


def test_the_same_feed_gives_the_same_ids():
    text = feed_text("UID:s\r\nSUMMARY:Same\r\nDTSTART:20300310T100000Z")
    assert read(text).days[0].external_id == read(text).days[0].external_id
