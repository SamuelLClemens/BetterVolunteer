"""L9: Pick your first day shows open days in the member's country, their city first, or the promise to be told; the notice job tells a member once when days open where they live."""

from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events import openings
from apps.notify.models import Notice

from .conftest import make_day  # noqa: F401  (shared fixtures arrive through conftest)

URL = "/en/home/first-day/"


@pytest.fixture
def joined(volunteer):
    volunteer.country, volunteer.city = "US", "Boston"
    volunteer.save(update_fields=["country", "city"])
    return volunteer


@pytest.mark.django_db
def test_the_page_promises_to_tell_a_member_when_no_day_is_open(client, joined):
    client.force_login(joined)
    html = client.get(URL).content.decode()
    assert "No volunteer day is open for you yet" in html and "Pantry" not in html


@pytest.mark.django_db
def test_the_page_lists_days_of_the_members_country_with_their_city_first(client, joined, org):
    make_day(org, title="Austin pantry", city="Austin", country="US")
    make_day(
        org,
        title="Boston garden",
        city="Boston",
        country="US",
        starts_at=timezone.now() + timedelta(days=9),
    )
    make_day(org, title="Haifa beach", city="Haifa", country="IL")
    client.force_login(joined)
    html = client.get(URL).content.decode()
    assert html.index("Boston garden") < html.index("Austin pantry") and "Haifa beach" not in html


@pytest.mark.django_db
def test_a_member_joining_lands_on_the_page_and_anonymous_visitors_log_in(client, joined):
    assert client.get(URL).status_code == 302
    from apps.accounts import services

    assert services.after_join_url(joined) == reverse("home:first_day")


@pytest.mark.django_db
def test_the_open_days_notice_is_made_once_per_place(joined, org, volunteer):
    assert openings.notify() == 0
    make_day(org, city="Boston", country="US")
    assert openings.notify() == 1 and openings.notify() == 0
    assert Notice.objects.filter(user=joined, kind="days_open").count() == 1
