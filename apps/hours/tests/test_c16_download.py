"""C16: a volunteer downloads their own verified hours as a spreadsheet file; the totals match the page; another person's rows never appear; a cell that could run as a formula is plain text."""

import csv
import io

from django.urls import reverse

from apps.hours import services

from .conftest import log_hours, member_of


def verify(org, coordinator, entry):
    services.decide(member_of(org, coordinator), entry, "verified", "")


def rows_of(response):
    text = response.content.decode("utf-8")
    assert text.startswith("﻿")
    return list(csv.reader(io.StringIO(text[1:])))


def test_a_volunteer_downloads_only_their_own_verified_hours(
    client, org, coordinator, volunteer, second_volunteer
):
    verify(org, coordinator, log_hours(volunteer, org, minutes=90))
    log_hours(second_volunteer, org, minutes=45)
    client.force_login(volunteer)
    response = client.get(reverse("hours:download"))
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    rows = rows_of(response)
    assert len(rows) == 3
    assert rows[1][1] == org.name
    assert rows[-1][3] == "90"
    client.force_login(second_volunteer)
    assert (
        len(rows_of(client.get(reverse("hours:download")))) == 2
    )  # a waiting entry is not counted


def test_a_formula_looking_name_is_plain_text(client, org, coordinator, volunteer):
    org.name = "=HYPERLINK(1)"
    org.save()
    verify(org, coordinator, log_hours(volunteer, org))
    client.force_login(volunteer)
    assert rows_of(client.get(reverse("hours:download")))[1][1] == "'=HYPERLINK(1)"


def test_hebrew_survives_and_a_visitor_is_sent_to_log_in(client, org, coordinator, volunteer):
    org.name = "בנק המזון"
    org.save()
    verify(org, coordinator, log_hours(volunteer, org))
    assert client.get(reverse("hours:download")).status_code == 302
    client.force_login(volunteer)
    assert "בנק המזון" in client.get(reverse("hours:download")).content.decode("utf-8")


def test_a_bad_range_is_404(client, volunteer):
    client.force_login(volunteer)
    assert client.get(reverse("hours:download") + "?start=x&end=y").status_code == 404
