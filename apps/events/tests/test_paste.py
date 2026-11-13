"""Paste to draft (OP1): what the plain-rule reader finds in a pasted announcement, and what it leaves alone."""

from datetime import date

from apps.events import paste

TODAY = date(2035, 5, 1)  # a Tuesday


def read(text):
    return paste.read(text, TODAY)


def test_a_full_announcement():
    day, role, found = read(
        "Sort food at Riverside Pantry\nSaturday 14 Dec, 10am-1pm at 12 Oak Street, Springfield. We need 6 volunteers, ages 16+. Bring closed shoes and water."
    )
    assert day["title"] == "Sort food at Riverside Pantry"
    assert (day["starts_at"].month, day["starts_at"].day) == (12, 14)
    assert (day["starts_at"].hour, day["ends_at"].hour) == (10, 13)
    assert day["address"] == "12 Oak Street"
    assert (
        role["spots"] == 6 and role["min_age"] == 16 and role["bring"] == "closed shoes and water"
    )
    assert {"title", "date", "times", "address", "spots", "age", "bring"} <= set(found)


def test_a_date_without_a_year_is_the_next_one():
    assert read("Beach clean-up 3 March")[0]["starts_at"].year == 2036
    assert read("Beach clean-up 3 June")[0]["starts_at"].year == 2035


def test_iso_dates_and_weekday_names():
    assert read("Garden day 2035-09-02")[0]["starts_at"].date() == date(2035, 9, 2)
    assert read("Garden day on Friday")[0]["starts_at"].date() == date(2035, 5, 4)


def test_every_week_makes_a_weekly_repeat():
    day = read("Tutoring every Thursday at 4pm-6pm")[0]
    assert day["repeat"] == "weekly" and day["starts_at"].hour == 16


def test_ongoing_and_online_are_recognised():
    day = read("Online mentoring, ongoing, flexible hours")[0]
    assert day["kind"] == "ongoing" and day["remote"] is True and "address" not in day


def test_skills_are_found_by_label_or_common_word():
    role = read("Drivers wanted to deliver boxes. First aid is a plus. Tutor for homework.")[1]
    assert {"driving", "first-aid", "tutoring"} <= set(role["skills_required"])


def test_nothing_is_invented():
    day, role, found = read("")
    assert day == {} and role == {} and found == []
    day, role, found = read("Come and help us")
    assert "starts_at" not in day and "spots" not in role
