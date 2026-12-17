"""My hours in pages (BV-REW2): the waiting entries stay on top, every other entry is on exactly one page of ten, newest first, and nothing is cut off at a hundred."""

import re
from datetime import timedelta

from django.utils import timezone

from apps.hours.models import HourEntry

PAGE = "/en/hours/"


def make(volunteer, org, count, status="verified"):
    today = timezone.now().date()
    for back in range(count):
        HourEntry.objects.create(
            user=volunteer,
            org=org,
            worked_on=today - timedelta(days=back + 1),
            minutes=60,
            status=status,
            description=f"Row {status} {back}",
            decided_at=timezone.now() if status != "pending" else None,
        )


def rows(html):
    return re.findall(r"Row (?:verified|declined|pending) \d+", html)


def test_more_than_a_hundred_entries_are_all_reachable_in_pages_of_ten(client, org, volunteer):
    make(volunteer, org, 125)
    client.force_login(volunteer)
    seen = []
    for page in range(1, 14):
        found = rows(client.get(f"{PAGE}?page={page}").content.decode())
        assert len(found) == (10 if page < 13 else 5)
        seen += found
    assert seen == [f"Row verified {n}" for n in range(125)]  # newest first, none twice, none lost


def test_the_first_page_has_a_pager_and_a_short_list_has_none(client, org, volunteer):
    make(volunteer, org, 11)
    client.force_login(volunteer)
    first = client.get(PAGE).content.decode()
    assert "Page 1 of 2" in first and 'rel="next"' in first and 'href="?page=2#history"' in first
    assert 'rel="prev"' not in first
    HourEntry.objects.filter(description__endswith="10").delete()
    assert "Page 1 of" not in client.get(PAGE).content.decode()


def test_waiting_entries_stay_on_every_page_load_apart_from_the_pages(client, org, volunteer):
    make(volunteer, org, 12)
    make(volunteer, org, 2, status="pending")
    client.force_login(volunteer)
    for page in (1, 2):
        html = client.get(f"{PAGE}?page={page}").content.decode()
        assert html.count("Row pending") == 2
    assert len(rows(client.get(f"{PAGE}?page=1").content.decode())) == 12  # 2 waiting + 10


def test_declined_entries_are_paged_with_the_rest_under_their_own_heading(client, org, volunteer):
    make(volunteer, org, 3, status="declined")
    client.force_login(volunteer)
    html = client.get(PAGE).content.decode()
    assert "Not counted" in html and html.count("Row declined") == 3


def test_a_bad_or_far_page_number_still_shows_a_page(client, org, volunteer):
    make(volunteer, org, 15)
    client.force_login(volunteer)
    assert len(rows(client.get(f"{PAGE}?page=abc").content.decode())) == 10
    assert len(rows(client.get(f"{PAGE}?page=500").content.decode())) == 5


def test_a_strange_page_number_never_breaks_the_page(client, org, volunteer):
    make(volunteer, org, 12)
    client.force_login(volunteer)
    for raw in ("²", "٣", "9" * 5000, "-1", "0"):
        assert client.get(PAGE, {"page": raw}).status_code == 200
