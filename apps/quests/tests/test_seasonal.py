"""GM1 seasonal quests: windows from each country's calendar (a fixed date, a weekday rule, a holiday, a national day), shown while open or soon; only verified days of enough minutes finish one."""

from datetime import date, timedelta

from apps.quests import config, seasonal
from apps.quests.days import Day


def quest(quest_id):
    return next(item for item in config.settings().seasonal if item["id"] == quest_id)


def test_mlk_day_is_the_third_monday_of_january():
    assert seasonal.window(quest("mlk-day"), "US", date(2027, 1, 17)) == (
        date(2027, 1, 16),
        date(2027, 1, 19),
        "open",
    )


def test_giving_tuesday_is_the_tuesday_after_thanksgiving():
    found = seasonal.anchors(quest("giving-tuesday")["window"], "US", [2026, 2027])
    assert found == [date(2026, 12, 1), date(2027, 11, 30)]


def test_the_ninth_of_september_window_is_fixed():
    assert seasonal.window(quest("september-11"), "US", date(2026, 9, 11)) == (
        date(2026, 9, 9),
        date(2026, 9, 12),
        "open",
    )


def test_the_food_drive_follows_the_israeli_calendar():
    assert seasonal.window(quest("holiday-food-drive"), "IL", date(2026, 9, 1)) == (
        date(2026, 8, 29),
        date(2026, 9, 12),
        "open",
    )


def test_good_deeds_day_comes_from_the_national_days_file(monkeypatch):
    listed = {"days": [{"id": "good-deeds-day-2030", "date": "2030-03-24", "markets": ["IL"]}]}
    monkeypatch.setattr(seasonal.data, "load", lambda name, country=None: listed)
    assert seasonal.window(quest("good-deeds-day"), "IL", date(2030, 3, 20)) == (
        date(2030, 3, 17),
        date(2030, 3, 31),
        "open",
    )


def test_a_quest_shows_only_while_open_or_soon():
    rule = quest("mlk-day")
    assert seasonal.window(rule, "US", date(2026, 12, 20)) == (
        date(2027, 1, 16),
        date(2027, 1, 19),
        "soon",
    )
    assert seasonal.window(rule, "US", date(2026, 10, 20)) is None
    assert seasonal.window(rule, "US", date(2027, 1, 25)) is None


def test_each_country_sees_only_its_own_quests():
    assert {q.key for q in seasonal.seasonal((), "IL", date(2026, 9, 1))} == {"holiday-food-drive"}
    assert {q.key for q in seasonal.seasonal((), "US", date(2026, 9, 1))} == {"september-11"}


def test_a_food_drive_needs_a_verified_food_day_of_enough_minutes():
    today = date(2026, 9, 6)

    def done(*found):
        return seasonal.seasonal(found, "IL", today)[0].done

    assert done(Day(date(2026, 9, 5), 90, 90, {"food": 90}))
    assert not done(Day(date(2026, 9, 5), 90, 90, {"health": 90}))  # another cause
    assert not done(Day(date(2026, 9, 5), 30, 30, {"food": 30}))  # too short
    assert not done(Day(date(2026, 8, 1), 90, 90, {"food": 90}))  # before the window
    assert not done()


def test_a_day_without_a_cause_finishes_a_quest_that_names_none():
    today = date(2026, 9, 10)
    found = seasonal.seasonal((Day(date(2026, 9, 10), 60, 60),), "US", today)
    assert [(q.key, q.done) for q in found] == [("september-11", True)]


def test_every_rule_runs_on_every_month_for_both_countries():
    day = date(2026, 1, 1)
    for _ in range(40):
        for country in ("US", "IL"):
            seasonal.seasonal((), country, day)
        day += timedelta(days=31)
