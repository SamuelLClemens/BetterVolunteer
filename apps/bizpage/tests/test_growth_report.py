"""The floor on the growth numbers (BZ3): a figure that rests on fewer than 10 people is never printed, whatever the counts behind it, and no total is printed."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from apps.measures import rules

from .. import config, growth, report

START, END = datetime(2026, 8, 27, tzinfo=UTC), datetime(2026, 11, 25, tzinfo=UTC)
RELEASED = "Units released to members"


def numbers(people, **more):
    """Numbers in which every count of people is `people` and every other count is large, so only the floor can hide a cell."""
    base = {
        "since": START,
        "until": END,
        "days": 90,
        "currency": "USD",
        "new": people,
        "returning": people,
        "repeat": people,
        "people": people,
        "visits": 1000,
        "costed_people": people,
        "costed_visits": 1000,
        "cost": Decimal("9999"),
        "units": dict.fromkeys(growth.KINDS, 500),
        "members": dict.fromkeys(growth.KINDS, people),
        "reached": people,
    }
    return growth.Numbers(**{**base, **more})


def rows(built):
    return {str(row.label): row.cell for _title, group in built.groups for row in group}


def test_the_floor_is_the_one_in_measures_and_no_file_can_lower_it():
    assert config.FLOOR == rules.FLOOR == 10


@pytest.mark.parametrize("people", range(10))
def test_nothing_that_rests_on_fewer_than_ten_people_is_printed(people):
    shown = rows(report.build(numbers(people)))
    for label, cell in shown.items():
        if label == RELEASED:  # the business's own stock: no member stands behind it
            assert (cell.state, cell.text) == ("value", "500")
        else:
            assert cell.state == "hidden", label
            assert str(cell.text) == "Fewer than 10", label


def test_from_ten_people_up_every_figure_shows():
    shown = rows(report.build(numbers(10)))
    assert {cell.state for cell in shown.values()} == {"value"}
    assert shown["New volunteer-customers"].text == "10"
    assert shown["Repeat rate"].text == "100%"
    assert shown["Units claimed"].text == "500"


def test_a_figure_with_one_part_under_ten_hides_while_the_other_shows():
    built = rows(report.build(numbers(40, new=9, repeat=9)))
    assert built["New volunteer-customers"].state == "hidden"
    assert built["Returning volunteer-customers"].text == "40"
    assert built["Repeat rate"].state == "hidden"  # 9 of 40: the numerator is under the floor


def test_only_the_expected_rows_exist_so_no_total_can_slip_in():
    assert list(rows(report.build(numbers(12)))) == [
        "New volunteer-customers",
        "Returning volunteer-customers",
        "Repeat rate",
        "Visits",
        "Perk cost",
        "Cost for each visit",
        RELEASED,
        "Units held for members",
        "Units claimed",
        "Units used",
        "Units donated to the Community Pool",
        "Units that came back unused after a member had them",
        "Members reached",
    ]


def test_money_reads_as_people_write_it():
    shown = rows(report.build(numbers(15, cost=Decimal("412.5"), costed_visits=15)))
    assert shown["Perk cost"].text == "$412.50"
    assert shown["Cost for each visit"].text == "$27.50"
    free = rows(report.build(numbers(15, cost=Decimal(0), costed_visits=15)))
    assert free["Perk cost"].text == "$0"


def test_a_country_without_a_currency_says_not_measured_instead_of_guessing():
    shown = rows(report.build(numbers(50, currency="")))
    assert shown["Perk cost"].state == shown["Cost for each visit"].state == "absent"


def test_the_window_is_named_by_its_first_and_last_day():
    built = report.build(numbers(12))
    assert (built.since.isoformat(), built.until.isoformat(), built.days) == (
        "2026-08-27",
        "2026-11-25",
        90,
    )
