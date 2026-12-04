"""CG1: the calendar page offers Month, Week, Day and Agenda at /calendar/; one list holds posted days, days listed elsewhere and observances; Mine marks and narrows; every address keeps working; one country at a time; the subscribe file follows the filters; no inline style; each cause has a colour."""

import re
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events import causes, services
from apps.events.calview import layout
from apps.events.calview.params import VIEWS
from apps.events.models import EventCause
from apps.events.tests.conftest import make_day
from apps.external import config
from apps.external.models import ExternalDay, ExternalSource

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("noon")]
PAGE = "/en/calendar/"
CSS = Path(__file__).resolve().parents[1] / "static" / "events" / "calgrid.css"


def at_nine(offset=3, hours=3):
    """Nine in the morning (venue clock, Jerusalem) `offset` days from today, as a (start, end) in UTC."""
    day = timezone.localdate() + timedelta(days=offset)
    start = datetime(day.year, day.month, day.day, 6, 0, tzinfo=UTC)  # 09:00 or 08:00 in Jerusalem
    return start, start + timedelta(hours=hours)


def listed_day(market="US", title="Trail day", all_day=False, offset=3):
    source, _made = ExternalSource.objects.get_or_create(
        provider="nps",
        defaults={"url": "https://nps.example.org/", "market": market, "label": "nps"},
    )
    start = timezone.now() + timedelta(days=offset)
    return ExternalDay.objects.create(
        source=source, external_id=title, title=title, starts_at=start,
        ends_at=start + timedelta(hours=2), timezone="UTC", all_day=all_day,
        local_date=start.date(), original_url="https://example.org/day",
        expires_at=start + timedelta(days=2), last_seen_at=timezone.now(), org_name="Org",
    )  # fmt: skip


@pytest.fixture
def listing_on(monkeypatch):
    monkeypatch.setattr(config, "providers_on", lambda: ["nps"])
    monkeypatch.setattr(config, "settings", lambda: replace(config.Settings(), nps_enabled=True))


def get(client, **query):
    return client.get(PAGE, query)


def day_in(offset):
    return timezone.localdate() + timedelta(days=offset)


# --- the four views -----------------------------------------------------------------------------


@pytest.mark.parametrize("view", VIEWS)
def test_every_view_renders_with_the_controls(client, org, view):
    start, end = at_nine()
    make_day(org, title="Pantry shift", starts_at=start, ends_at=end)
    html = get(client, view=view, date=day_in(3).isoformat()).content.decode()
    assert "Pantry shift" in html
    assert 'aria-current="true">' in html and "Today</a>" in html
    for letter in "mwdatjk":
        assert f'data-key="{letter}"' in html and f'aria-keyshortcuts="{letter}"' in html
    assert "style=" not in html  # strict CSP: no inline style


def test_month_is_the_default_and_still_a_table(client, db):
    html = client.get(PAGE).content.decode()
    assert 'class="cv-month"' in html and '<th scope="col">' in html


def test_week_has_seven_columns_with_a_timed_block_in_its_start_row(client, org):
    start, end = at_nine(hours=2)
    make_day(org, title="Pantry shift", starts_at=start, ends_at=end)
    context = get(client, view="week", date=day_in(3).isoformat()).context
    grid = context["grid"]
    assert len(grid.columns) == 7 and context["view"] == "week"
    placed = [one for column in grid.columns for one in column.timed]
    assert len(placed) == 1
    one = placed[0]
    assert one.span == 4 and one.item.title == "Pantry shift"  # two hours, four half-hour rows
    first_hour = int(grid.hours[0][1].hour)
    assert one.row == (one.item.start // 60 - first_hour) * 2 + 1


def test_day_is_one_column_and_week_starts_on_the_countrys_first_weekday(client, org):
    context = get(client, view="day", date=day_in(1).isoformat()).context
    assert len(context["grid"].columns) == 1 and context["first"] == day_in(1)
    week = get(client, view="week", date=day_in(1).isoformat()).context
    assert week["first"] <= day_in(1) <= week["last"] and (week["last"] - week["first"]).days == 6


def test_agenda_groups_days_by_date_and_lists_only_dates_with_something(client, org):
    for offset, title in ((2, "Early"), (9, "Later")):
        start, end = at_nine(offset)
        make_day(org, title=title, starts_at=start, ends_at=end)
    context = get(client, view="agenda", date=timezone.localdate().isoformat()).context
    found = {
        title: day for day, rows, _url in context["groups"] for i in rows for title in [i.title]
    }
    assert found["Early"] == day_in(2) and found["Later"] == day_in(9)
    assert all(rows for _day, rows, _url in context["groups"])


def test_navigation_steps_by_the_views_own_unit_and_stops_at_the_edges(client, db):
    today = timezone.localdate()
    week = get(client, view="week", date=today.isoformat()).context["nav"]
    assert f"date={(today + timedelta(days=7)).isoformat()}" in week["next"][0]
    assert f"date={(today - timedelta(days=7)).isoformat()}" in week["previous"][0]
    far = get(client, view="day", date=(today + timedelta(days=1000)).isoformat())
    assert far.status_code == 302  # outside the months the calendar opens: the nearest one
    edge = far.headers["Location"]
    assert get(client, view="day", date=edge.split("date=")[1][:10]).status_code == 200


# --- one list, Mine, causes ---------------------------------------------------------------------


def test_a_day_listed_elsewhere_shares_the_list_and_the_agenda(client, org, listing_on):
    listed_day(title="Park trail day")
    start, end = at_nine()
    make_day(org, title="Pantry shift", starts_at=start, ends_at=end)
    html = get(client, view="agenda", date=timezone.localdate().isoformat()).content.decode()
    assert "Park trail day" in html and "Pantry shift" in html and "From nps" in html
    assert get(client, view="week", date=day_in(3).isoformat()).context["empty"] is False


def test_an_all_day_listed_day_sits_in_the_all_day_row_and_a_filter_hides_it(
    client, org, listing_on
):
    listed_day(title="Park trail day", all_day=True, offset=2)
    grid = get(client, view="week", date=day_in(2).isoformat()).context["grid"]
    rows = [i.title for c in grid.columns for i in c.all_day]
    assert "Park trail day" in rows and not any(c.timed for c in grid.columns)
    narrowed = get(client, view="week", date=day_in(2).isoformat(), cause="food").context["grid"]
    assert all(i.kind == "obs" for c in narrowed.columns for i in c.all_day)


def test_each_cause_has_a_colour_class_and_a_line_in_the_stylesheet(client, org):
    start, end = at_nine()
    day = make_day(org, title="Pantry shift", starts_at=start, ends_at=end)
    EventCause.objects.create(event=day, cause="food")
    html = get(client, view="day", date=day_in(3).isoformat()).content.decode()
    assert "cv-cause-food" in html
    sheet = CSS.read_text(encoding="utf-8")
    for slug, _label in causes.choices():
        assert f".cv-cause-{slug} {{" in sheet, slug


def test_the_cause_filter_narrows_every_view_and_the_cause_name_is_beside_the_colour(client, org):
    start, end = at_nine()
    food = make_day(org, title="Food day", starts_at=start, ends_at=end)
    make_day(org, title="Other day", starts_at=start, ends_at=end)
    EventCause.objects.create(event=food, cause="food")
    for view in VIEWS:
        html = get(client, view=view, date=day_in(3).isoformat(), cause="food").content.decode()
        assert "Food day" in html and "Other day" not in html, view
    assert "Food and hunger" in get(client, view="agenda").content.decode()


def test_mine_marks_the_members_days_and_only_mine_narrows(client, org, volunteer):
    start, end = at_nine()
    joined = make_day(org, title="Joined day", starts_at=start, ends_at=end)
    make_day(org, title="Other day", starts_at=start, ends_at=end)
    services.join(volunteer, joined)
    client.force_login(volunteer)
    both = get(client, view="day", date=day_in(3).isoformat()).content.decode()
    assert "Joined day" in both and "Other day" in both and ">Joined<" in both
    mine = get(client, view="day", date=day_in(3).isoformat(), mine="1").content.decode()
    assert "Joined day" in mine and "Other day" not in mine


def test_a_visitor_gets_no_mine_switch_and_mine_is_ignored(client, org):
    response = get(client, view="week", mine="1")
    assert ">Mine</a>" not in response.content.decode() and response.context["p"].mine is False


# --- addresses that already existed -----------------------------------------------------------


def test_the_list_view_keeps_its_301_to_find(client, db):
    response = get(client, view="list", cause="food")
    assert response.status_code == 301 and response.headers["Location"].startswith("/en/find/?")
    assert "cause=food" in response.headers["Location"]


def test_the_old_month_day_and_mine_links_land_on_the_month_with_its_day_panel(
    client, org, volunteer
):
    start, end = at_nine(5)
    joined = make_day(org, title="Chosen day", starts_at=start, ends_at=end)
    services.join(volunteer, joined)
    client.force_login(volunteer)
    target = day_in(5)
    month = f"{target.year:04d}-{target.month:02d}"
    html = get(client, month=month, day=target.isoformat(), mine="1").content.decode()
    panel = html.split('id="day-panel"')[1]
    assert "Chosen day" in panel and html.count("is-selected") >= 1


# --- one country at a time (M1) -----------------------------------------------------------------


@pytest.mark.parametrize(("market", "other"), (("US", "IL"), ("IL", "US")))
@pytest.mark.parametrize("view", VIEWS)
def test_each_view_shows_only_the_visitors_country(client, org, listing_on, market, other, view):
    start, end = at_nine()
    make_day(org, title="Own day", country=market, starts_at=start, ends_at=end)
    make_day(org, title="Foreign day", country=other, starts_at=start, ends_at=end)
    listed_day(market=other, title="Foreign listed")
    client.cookies["bv_market"] = market
    html = get(client, view=view, date=day_in(3).isoformat()).content.decode()
    assert "Own day" in html and "Foreign day" not in html and "Foreign listed" not in html
    assert f"/calendar/{other.lower()}.ics" not in html


def test_mine_never_shows_the_other_countrys_day(client, org, volunteer):
    start, end = at_nine()
    foreign = make_day(org, title="Foreign day", country="IL", starts_at=start, ends_at=end)
    services.join(volunteer, foreign)
    client.force_login(volunteer)
    client.cookies["bv_market"] = "US"
    html = get(client, view="agenda", date=timezone.localdate().isoformat(), mine="1")
    assert "Foreign day" not in html.content.decode()


# --- the subscribe address per filter ---------------------------------------------------------


def test_the_page_offers_a_subscribe_address_that_carries_the_filters(client, db):
    plain = get(client, view="week").context["feed"]
    assert plain.endswith("/calendar/us.ics")
    narrowed = get(client, view="week", cause="food", need="adults").context["feed"]
    assert narrowed.startswith(plain) and "cause=food" in narrowed
    html = get(client, view="week", cause="food", mine="1").content.decode()
    assert "mine" not in html.split('class="cv-feed"')[1].split("</p>")[0]


def test_the_filtered_feed_holds_only_matching_days_and_no_observances(client, org):
    start, end = at_nine()
    food = make_day(org, title="Food day", starts_at=start, ends_at=end)
    make_day(org, title="Other day", starts_at=start, ends_at=end)
    EventCause.objects.create(event=food, cause="food")
    everything = client.get("/en/calendar/us.ics").content.decode()
    assert "Food day" in everything and "Other day" in everything and "obs-" in everything
    only = client.get("/en/calendar/us.ics?cause=food").content.decode()
    assert "Food day" in only and "Other day" not in only and "obs-" not in only
    assert only.startswith("BEGIN:VCALENDAR") and only.rstrip().endswith("END:VCALENDAR")
    assert "@example.com" not in only


# --- layout ------------------------------------------------------------------------------------


def test_overlapping_items_take_separate_lanes_and_never_pass_the_last_row():
    one = layout.Placed(type("I", (), {"start": 540, "end": 600})(), 1, 2, 1)
    two = layout.Placed(type("I", (), {"start": 570, "end": 660})(), 1, 3, 1)
    assert layout._lanes([one, two]) == 2 and {one.lane, two.lane} == {1, 2}


def test_a_late_day_extends_the_grid_to_its_end():
    from apps.events.calview.items import Item

    late = Item("day", "Night shift", date(2030, 1, 1), 21 * 60, 1440, "/x/")
    result = layout.grid([date(2030, 1, 1)], {date(2030, 1, 1): [late]}, date(2030, 1, 2), str)
    assert result.rows == (24 - 8) * 2
    only = result.columns[0].timed[0]
    assert only.row + only.span - 1 <= result.rows


def test_every_css_class_a_grid_can_ask_for_exists():
    sheet = CSS.read_text(encoding="utf-8")
    for rows in range(2, 49, 2):
        assert f".cv-rows-{rows} .cv-col" in sheet
    for number in range(1, 49):
        assert f".cv-rs-{number} " in sheet and f".cv-sp-{number} " in sheet
    assert re.search(r"\.cv-lanes-4 ", sheet) and re.search(r"\.cv-cols-7 ", sheet)


def test_the_page_names_the_views_to_screen_readers_and_has_one_h1(client, db):
    html = client.get(PAGE).content.decode()
    assert html.count("<h1") == 1 and 'aria-label="View"' in html
    assert reverse("events:calendar") == PAGE
