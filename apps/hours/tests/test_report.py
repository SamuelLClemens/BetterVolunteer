"""L8b: the funder's hours report. A coordinator downloads verified hours for a range; another nonprofit's team gets nothing; a cell that could run as a formula is plain text; the report reads and never writes; it is off until its switch is on."""

import csv
import io

import pytest
from django.urls import reverse

from apps.hours import report
from apps.hours.models import HourEntry

from .conftest import log_hours, member_of, yesterday


@pytest.fixture(autouse=True)
def open_report(settings):
    settings.HOURS_REPORT_OPEN = True


def verified(org, coordinator, volunteer, **fields):
    entry = log_hours(volunteer, org, **fields)
    from apps.hours import services

    services.decide(member_of(org, coordinator), entry, "verified", "")
    return entry


def url(org, name="report_csv", **query):
    base = reverse(f"hours:{name}", kwargs={"org": org.slug})
    return base + "?" + "&".join(f"{k}={v}" for k, v in query.items())


def rows_of(response):
    text = response.content.decode("utf-8")
    assert text.startswith("﻿")
    return list(csv.reader(io.StringIO(text[1:])))


def test_a_coordinator_downloads_the_verified_hours(client, org, coordinator, volunteer):
    verified(org, coordinator, volunteer, minutes=90)
    log_hours(volunteer, org, minutes=30, description="Still waiting")  # waiting hours stay out
    client.force_login(coordinator)
    day = yesterday().isoformat()
    response = client.get(url(org, start=day, end=day))
    assert response["Content-Type"].startswith("text/csv")
    assert "attachment" in response["Content-Disposition"]
    table = rows_of(response)
    assert len(table) == 3  # header, one entry, total
    assert table[1][3] == "90" and table[-1][3] == "90" and table[-1][4] == "1.50"
    assert volunteer.email not in response.content.decode()


def test_hebrew_names_survive(client, org, coordinator, volunteer):
    volunteer.display_name = "דנה"
    volunteer.save()
    verified(org, coordinator, volunteer)
    client.force_login(coordinator)
    day = yesterday().isoformat()
    assert "דנה" in rows_of(client.get(url(org, start=day, end=day)))[1]


def test_a_formula_in_a_name_is_made_plain(volunteer):
    for text in ("=1+1", "+1", "-1", "@SUM(A1)"):
        assert report.plain(text) == "'" + text
    assert report.plain("Dana") == "Dana"


def test_another_organizations_team_and_plain_volunteers_are_kept_out(
    client, org, other_org, coordinator, volunteer, second_volunteer
):
    day = yesterday().isoformat()
    client.force_login(second_volunteer)
    assert client.get(url(org, start=day, end=day)).status_code == 404
    client.force_login(volunteer)
    assert client.get(url(org, start=day, end=day)).status_code == 404
    client.logout()
    assert client.get(url(org, start=day, end=day)).status_code == 302


def test_it_is_off_until_the_switch_is_on(client, org, coordinator, settings):
    settings.HOURS_REPORT_OPEN = False
    client.force_login(coordinator)
    assert client.get(url(org, "report")).status_code == 404


def test_the_range_is_checked_and_the_report_writes_nothing(client, org, coordinator, volunteer):
    verified(org, coordinator, volunteer)
    client.force_login(coordinator)
    before = list(HourEntry.objects.values_list("pk", "status", "minutes"))
    assert client.get(url(org, start="2026-02-01", end="2026-01-01")).status_code == 404
    assert client.get(url(org, start="2024-01-01", end="2026-01-01")).status_code == 404
    page = client.get(url(org, "report", start="2026-02-01", end="2026-01-01"))
    assert "comes before the first" in page.content.decode()
    client.get(url(org, start=yesterday().isoformat(), end=yesterday().isoformat()))
    assert list(HourEntry.objects.values_list("pk", "status", "minutes")) == before
