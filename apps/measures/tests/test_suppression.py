"""The floor: no count under ten is printed, a share is hidden when its numerator or its denominator is under ten, a median is hidden under ten entries, and every hidden cell reads "Fewer than 10"; a sweep over random figures proves it for the whole page."""

import random

import pytest

from apps.measures import catalogue, figures, rules, services


def test_a_count_under_the_floor_is_hidden():
    assert rules.count(9) == rules.Cell(rules.HIDDEN, "hidden")
    assert rules.count(0).state == "hidden"
    assert rules.count(10) == rules.Cell("10", "value")
    assert str(rules.count(9).text) == "Fewer than 10"


def test_hours_are_whole_and_the_floor_applies_to_them():
    assert rules.hours(9 * 60 + 59).state == "hidden"
    assert rules.hours(10 * 60).text == "10"


@pytest.mark.parametrize(("numerator", "denominator"), [(9, 100), (100, 9), (9, 9), (0, 40)])
def test_a_share_is_hidden_when_either_count_is_under_the_floor(numerator, denominator):
    assert rules.share(rules.Ratio(numerator, denominator)).state == "hidden"


def test_a_share_prints_when_both_counts_reach_the_floor():
    assert rules.share(rules.Ratio(10, 10)).text == "100%"
    assert rules.share(rules.Ratio(30, 100)).text == "30%"


def test_a_median_is_hidden_under_ten_entries_and_banded_against_its_target():
    assert rules.median(rules.Median(5.0, 9), under=24).state == "hidden"
    assert rules.median(rules.Median(None, 12), under=24).state == "hidden"
    assert str(rules.median(rules.Median(5.0, 10), under=24).text) == "under 24 hours"
    assert str(rules.median(rules.Median(30.0, 10), under=24).text) == "24 hours or more"


def test_a_measure_without_stored_data_reads_not_measured():
    cell = rules.absent()
    assert cell.state == "absent"
    assert str(cell.text) == "Not measured"


def test_the_floor_is_fixed_in_code():
    assert rules.FLOOR == 10


def _random_figures(seed):
    """Every measure of the page given a figure that straddles the floor, for four metros."""
    rng = random.Random(seed)  # noqa: S311  (a fixed sweep for a test, not a secret)
    metros = ("nyc", "bos", "tlv", "jer")
    values = {}
    for measure in catalogue.MEASURES:
        if measure.kind == "count":
            values[measure.key] = {m: rng.randint(0, 25) for m in metros}
        elif measure.kind == "hours":
            values[measure.key] = {m: rng.randint(0, 25 * 60) for m in metros}
        elif measure.kind == "share":
            values[measure.key] = {
                m: rules.Ratio(rng.randint(0, 25), rng.randint(0, 25)) for m in metros
            }
        elif measure.kind == "median":
            values[measure.key] = {
                m: rules.Median(rng.uniform(0, 48), rng.randint(0, 25)) for m in metros
            }
    return values


def _expected(kind, figure):
    """(state, text) the page must print for one figure; text None when it is not a number."""
    if kind == "count":
        return ("hidden", "Fewer than 10") if figure < 10 else ("value", str(figure))
    if kind == "hours":
        hours = figure // 60
        return ("hidden", "Fewer than 10") if hours < 10 else ("value", str(hours))
    if kind == "share":
        if figure.numerator < 10 or figure.denominator < 10:
            return ("hidden", "Fewer than 10")
        return ("value", None)
    if kind == "median":
        if figure.sample < 10 or figure.hours is None:
            return ("hidden", "Fewer than 10")
        return ("value", None)
    return ("absent", "Not measured")


@pytest.mark.parametrize("seed", range(25))
def test_no_figure_of_the_page_is_printed_under_the_floor(monkeypatch, launch, seed):
    values = _random_figures(seed)
    monkeypatch.setattr(figures, "for_country", lambda country, win: values)
    for section in services.page()["sections"]:
        metro_ids = [metro.id for metro in services.confirmed_metros(section.code)]
        for group in section.groups:
            for row in group.rows:
                measure = next(m for m in catalogue.MEASURES if m.key == row.key)
                for metro_id, cell in zip(metro_ids, row.cells, strict=True):
                    figure = values.get(measure.key, {}).get(metro_id)
                    state, text = _expected(measure.kind, figure)
                    assert cell.state == state
                    if text is not None:
                        assert str(cell.text) == text
                    if state == "value" and measure.kind in ("count", "hours"):
                        assert int(str(cell.text)) >= 10
