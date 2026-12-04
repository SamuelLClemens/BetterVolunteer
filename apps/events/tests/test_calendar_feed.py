"""Package D pages: the month page shows the market's own observances on any clock, the subscribe feed of each country parses and holds nothing of the other country or of any person, and the Calendar menu item opens on observances."""

from datetime import UTC, datetime

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.core import launch, nav
from apps.events.tests.conftest import make_day

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("noon")]


def as_market(client, code):
    client.cookies["bv_market"] = code


def freeze(monkeypatch, moment):
    monkeypatch.setattr(timezone, "now", lambda: moment)


def month_page(client):
    return client.get(reverse("nearme:find"), {"view": "month"})


@pytest.mark.parametrize(
    "moment", [datetime(2029, 5, 10, 12, tzinfo=UTC), datetime(2034, 10, 3, 12, tzinfo=UTC)]
)
def test_the_month_page_shows_each_markets_own_observances(client, monkeypatch, moment):
    freeze(monkeypatch, moment)
    shown = {}
    for code in ("US", "IL"):
        as_market(client, code)
        context = month_page(client).context
        assert context["first"].year == moment.year and context["first"].month == moment.month
        shown[code] = {item.id for item, _near in context["observances"]}
        marked = [cell for row in context["weeks"] for cell in row if cell.observances]
        assert shown[code] and marked
        assert context["month_count"] == 0  # observances never count as volunteer days
    assert shown["IL"] & {"lag-baomer", "shavuot", "sukkot", "shemini-atzeret"}
    us_only = {"memorial-day", "columbus-day", "labor-day"}
    assert not (shown["IL"] & us_only) and shown["US"] & us_only


def test_estimated_entries_are_labelled_and_a_near_day_gets_its_link(client, monkeypatch, org):
    freeze(monkeypatch, datetime(2034, 10, 2, 12, tzinfo=UTC))
    make_day(
        org, title="Park cleanup", country="US", starts_at=datetime(2034, 10, 10, 15, tzinfo=UTC)
    )
    as_market(client, "US")
    response = month_page(client)
    links = {item.id: near for item, near in response.context["observances"]}
    assert "from=2034-10-06" in links["columbus-day"] and "to=2034-10-12" in links["columbus-day"]
    assert links["world-food-day"] is None  # no open day within three days of it
    body = response.content.decode()
    assert "Estimated date" in body and "Days near this date" in body
    assert reverse("events:feed", kwargs={"code": "us"}) in body


def unfold(body):
    return body.replace("\r\n ", "").split("\r\n")


def parse(body):
    """A strict reading of the feed: CRLF lines of at most 75 bytes, balanced blocks, every event with a UID, a start and a summary."""
    raw = body.split("\r\n")
    assert raw[-1] == "" and all(len(line.encode("utf-8")) <= 75 for line in raw)
    events, current, depth = [], None, 0
    for line in unfold(body)[:-1]:
        name, _, value = line.partition(":")
        if name == "BEGIN":
            depth += 1
            current = {} if value == "VEVENT" else current
        elif name == "END":
            depth -= 1
            if value == "VEVENT":
                events.append(current)
                current = None
        elif current is not None:
            current[name.split(";")[0]] = value
    assert depth == 0 and body.startswith("BEGIN:VCALENDAR\r\n")
    for event in events:
        assert {"UID", "DTSTART", "SUMMARY", "DTSTAMP"} <= set(event)
    return events


def test_each_countrys_feed_parses_and_keeps_to_its_country(client, org, monkeypatch):
    freeze(monkeypatch, datetime(2032, 6, 1, 12, tzinfo=UTC))
    make_day(org, title="Austin pantry", country="US", city="Austin", address="1 Hidden Lane")
    make_day(org, title="Haifa beach", country="IL", city="Haifa", address="2 Hidden Road")
    us = client.get(reverse("events:feed", kwargs={"code": "us"}))
    assert us.status_code == 200 and us["Content-Type"].startswith("text/calendar")
    events = parse(us.content.decode())
    titles = {event["SUMMARY"] for event in events}
    assert "Austin pantry" in titles and "Thanksgiving Day" in titles
    assert "Haifa beach" not in titles and "Yom Kippur" not in titles
    assert len({event["UID"] for event in events}) == len(events)
    body = us.content.decode()
    assert "Hidden Lane" not in body and "@example.com" not in body  # no address, no person
    with_dates = [event for event in events if event["UID"].startswith("obs-")]
    assert len(with_dates) >= 12
    il = client.get("/he/calendar/il.ics")
    il_titles = {event["SUMMARY"] for event in parse(il.content.decode())}
    assert "יום כיפור" in il_titles and "Haifa beach" in il_titles
    assert "Austin pantry" not in il_titles and "Thanksgiving Day" not in il_titles


def test_an_unknown_country_and_the_other_instance_answer_404(client, settings):
    assert client.get("/en/calendar/xx.ics").status_code == 404
    settings.BV_COUNTRY = "US"
    assert client.get("/en/calendar/il.ics").status_code == 404
    assert client.get("/en/calendar/us.ics").status_code == 200


def test_calendar_opens_on_observances_while_explore_waits_for_days():
    gates = launch.Gates("IL")
    assert gates.calendar is True and gates.days is False
    names = [item.url_name for item, _url in nav.items_for("visitor", gates=gates)]
    assert "events:calendar" in names and "nearme:find" not in names
