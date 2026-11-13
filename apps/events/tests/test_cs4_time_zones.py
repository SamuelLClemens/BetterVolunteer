"""CS4: a United States day shows its own local time zone (the venue's clock and the zone's abbreviation, whatever the reader's language or place), the day form offers each country's own zones first, and the default zone of a country is the first in its file."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.utils import dateformat

from apps.core import country
from apps.events.forms import DayForm

from .conftest import detail_url, make_day

WINTER = datetime(2035, 1, 16, 18, 0, tzinfo=UTC)
SUMMER = datetime(2035, 7, 17, 18, 0, tzinfo=UTC)
US_ZONES = country.time_zones("US")


@pytest.mark.parametrize("start", [WINTER, SUMMER], ids=["winter", "summer"])
@pytest.mark.parametrize("zone", US_ZONES)
def test_a_us_day_shows_its_own_clock_and_zone(client, org, zone, start):
    day = make_day(org, title=f"Day in {zone}", timezone=zone, starts_at=start)
    tz = ZoneInfo(zone)
    first, last = start.astimezone(tz), (start + timedelta(hours=3)).astimezone(tz)
    expected = f"{dateformat.format(first, 'P')}–{dateformat.format(last, 'P')} {first.tzname()}"
    page = client.get(detail_url(day)).content.decode()
    assert expected in page and "IST" not in page and "IDT" not in page


def test_the_zone_abbreviations_follow_the_season_and_the_place(client, org):
    cases = [
        ("America/Los_Angeles", WINTER, "PST"),
        ("America/Los_Angeles", SUMMER, "PDT"),
        ("America/Phoenix", SUMMER, "MST"),  # Arizona keeps standard time all year
        ("America/Denver", SUMMER, "MDT"),
        ("Pacific/Honolulu", SUMMER, "HST"),
        ("America/New_York", WINTER, "EST"),
    ]
    for zone, start, abbreviation in cases:
        day = make_day(org, title=zone, timezone=zone, starts_at=start)
        assert f" {abbreviation}</bdi>" in client.get(detail_url(day)).content.decode()


def test_a_us_day_keeps_its_zone_for_a_reader_in_hebrew(client, org):
    day = make_day(org, timezone="America/Los_Angeles", starts_at=WINTER)
    page = client.get(f"/he/opportunities/{day.pk}/").content.decode()
    assert " PST</bdi>" in page and "IST" not in page


def test_the_same_moment_reads_differently_in_each_zone(client, org):
    clocks = set()
    for zone in US_ZONES:
        day = make_day(org, title=zone, timezone=zone, starts_at=SUMMER)
        clocks.add(day.local_start.hour)
    assert clocks == {
        14,
        13,
        12,
        11,
        10,
        8,
    }  # Eastern, Central, Mountain and Arizona, Pacific, Alaska, Hawaii


def test_the_form_offers_the_nonprofits_own_countrys_zones_first_and_keeps_the_rest(org):
    org.country = "US"
    zones = [zone for zone, _label in DayForm(org=org).fields["timezone"].choices]
    assert tuple(zones[: len(US_ZONES)]) == US_ZONES and "Asia/Jerusalem" in zones
    org.country = "IL"
    zones = [zone for zone, _label in DayForm(org=org).fields["timezone"].choices]
    assert zones[0] == "Asia/Jerusalem" and set(zones) >= set(US_ZONES)


def test_a_new_day_starts_on_the_countrys_default_zone(org):
    for code, zone in (("US", "America/New_York"), ("IL", "Asia/Jerusalem")):
        org.country = code
        assert DayForm(org=org).initial["timezone"] == zone == country.default_time_zone(code)
