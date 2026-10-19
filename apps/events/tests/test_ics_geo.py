"""Calendar file and geofence tests: the .ics download, its escaping and folding, and the distance rules."""

from decimal import Decimal

from django.urls import reverse

from apps.events import geo, ics

from .conftest import FAR, make_day


def test_the_ics_download_is_a_valid_looking_calendar(client, org):
    day = make_day(
        org, title="Soup, bread; and more", starts_at=FAR, description="Line one\nLine two"
    )
    response = client.get(reverse("events:ics", kwargs={"pk": day.pk}))
    assert response["Content-Type"] == "text/calendar; charset=utf-8"
    assert f'filename="volunteer-day-{day.pk}.ics"' in response["Content-Disposition"]
    body = response.content.decode()
    assert body.startswith("BEGIN:VCALENDAR\r\n") and body.endswith("END:VCALENDAR\r\n")
    assert "\n" not in body.replace("\r\n", "")
    assert "DTSTART:20350514T070000Z" in body and "DTEND:20350514T100000Z" in body
    assert "SUMMARY:Soup\\, bread\\; and more" in body
    assert "Line one\\nLine two" in body
    assert "GEO:30.267200;-97.743100" in body and "STATUS:CONFIRMED" in body
    assert f"UID:day-{day.pk}@testserver" in body


def test_a_cancelled_day_says_so_in_the_file(client, org):
    day = make_day(org, status="cancelled")
    assert (
        "STATUS:CANCELLED"
        in client.get(reverse("events:ics", kwargs={"pk": day.pk})).content.decode()
    )


def test_long_lines_fold_at_75_bytes_without_splitting_a_character():
    text = ics.fold("SUMMARY:" + "ש" * 80)
    lines = text.split("\r\n ")
    assert all(len(line.encode()) <= 75 for line in lines)
    assert "".join(lines) == "SUMMARY:" + "ש" * 80


def test_escape_handles_every_special_character():
    assert ics.escape("a\\b;c,d\r\ne") == "a\\\\b\\;c\\,d\\ne"


def test_distance_between_known_points():
    assert geo.distance_m(0, 0, 0, 0) == 0
    one_degree = geo.distance_m(0, 0, 0, 1)
    assert 111_000 < one_degree < 111_400


def test_the_geofence_is_the_radius_around_the_pin(org):
    day = make_day(org, radius_m=100, latitude=Decimal("32.000000"), longitude=Decimal("34.000000"))
    assert geo.inside(day, 32.0005, 34.0)  # about 55 m north
    assert not geo.inside(day, 32.002, 34.0)  # about 222 m north
