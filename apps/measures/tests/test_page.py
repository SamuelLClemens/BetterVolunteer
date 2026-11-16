"""Coverage: every measure of section 13 is a row for each confirmed launch metro, a measure with no stored data reads "Not measured" in every metro and is named on the page, and a country with no confirmed metro gets no table."""

from dataclasses import replace

import pytest

from apps.measures import catalogue, rules, services
from apps.orgs import supply

pytestmark = pytest.mark.django_db

ABSENT = ("time_to_post", "find_sign_up", "belonging", "pilot_benefit", "pilot_interviews")


def _rows(section):
    return [row for group in section.groups for row in group.rows]


def _by_key(section):
    return {row.key: row for row in _rows(section)}


def test_every_measure_is_a_row_for_each_launch_metro(on, launch):
    page = services.page()
    assert [section.code for section in page["sections"]] == ["US", "IL"]
    for section in page["sections"]:
        assert len(section.metros) == 2
        rows = _rows(section)
        assert len(rows) == len(catalogue.MEASURES)
        assert all(len(row.cells) == 2 for row in rows)


def test_the_section_13_measures_are_all_present():
    keys = {measure.key for measure in catalogue.MEASURES}
    assert keys >= {
        "north_star",
        "opportunities",
        "posting",
        "time_to_post",
        "find_sign_up",
        "show_up",
        "second_day",
        "belonging",
        "spots",
        "redemptions",
        "repeat",
    }
    assert {m.key for m in catalogue.MEASURES if m.group == "pilot"} >= {
        "pilot_nonprofits",
        "pilot_businesses",
        "pilot_members",
        "pilot_auto",
        "pilot_verify",
        "pilot_benefit",
        "pilot_fraud",
        "pilot_interviews",
    }


def test_a_measure_without_stored_data_is_not_measured_in_every_metro(on, launch):
    for section in services.page()["sections"]:
        for key in ABSENT:
            row = _by_key(section)[key]
            assert all(cell.state == "absent" for cell in row.cells)
            assert all(str(cell.text) == "Not measured" for cell in row.cells)


def test_the_page_names_each_measure_with_no_stored_data(on, launch):
    page = services.page()
    labels = [str(m.label) for m in catalogue.MEASURES if m.key in ABSENT]
    assert sorted(page["absent"]) == sorted(labels)
    assert len(page["absent"]) == len(ABSENT)


def test_the_page_lists_the_unmeasured_measures_by_name(client, staff, on, launch):
    html = client.get("/en/measures/").content.decode()
    for measure in catalogue.MEASURES:
        if measure.key in ABSENT:
            assert str(measure.label) in html


def test_each_target_is_printed_beside_its_measure(on, launch):
    rows = _by_key(services.page()["sections"][0])
    assert rows["north_star"].target == "No DRAFT target in section 13 yet"
    assert rows["show_up"].target == "DRAFT target: 75%"
    assert rows["second_day"].target == "DRAFT target: 40% of first-timers"
    assert rows["pilot_verify"].target == "DRAFT target: under 24 hours"
    assert rows["time_to_post"].target == "DRAFT target: under 3 minutes"


def test_the_supply_label_names_the_window_in_days(on, launch):
    rows = _by_key(services.page()["sections"][0])
    assert rows["opportunities"].label == "Upcoming opportunities, next 30 days"


def test_a_country_without_a_confirmed_metro_has_no_table(client, staff, on, monkeypatch):
    only_nyc = replace(supply.settings(), launch_metros={"US": ("nyc",)})
    monkeypatch.setattr(supply, "settings", lambda: only_nyc)
    page = services.page()
    israel = next(section for section in page["sections"] if section.code == "IL")
    assert israel.metros == () and israel.groups == ()
    html = client.get("/en/measures/").content.decode()
    assert "No launch metro is confirmed for this country yet" in html


def test_the_countries_have_their_own_metros(on, launch):
    us, il = services.page()["sections"]
    assert us.metros == ("New York City", "Boston")
    assert il.metros == ("Tel Aviv-Yafo", "Jerusalem")


def test_the_hidden_label_is_the_floor_wording():
    assert str(rules.HIDDEN) == "Fewer than 10"
