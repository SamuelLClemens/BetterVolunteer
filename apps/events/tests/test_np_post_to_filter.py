"""NP1: a day posted through the team's form carries what the calendar filters read (cause, need, length, time of day), and cancelling removes it from the open list."""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.events.models import Event

from .test_manage import manage_url, payload


def test_a_posted_day_is_found_by_every_calendar_filter(client, org, coordinator):
    client.force_login(coordinator)
    day = (timezone.localdate() + timedelta(days=10)).isoformat()
    client.post(
        manage_url("new", org),
        payload(need="physical", causes=["food"], starts_at=f"{day}T10:00", ends_at=f"{day}T13:00"),
    )
    event = Event.objects.get()
    assert event.need == "physical" and event.cause_slugs == ["food"]
    page = reverse("events:calendar")
    month = {"month": day[:7], "view": "list"}
    for filters in (
        {"cause": "food"},
        {"need": "physical"},
        {"length": "half"},  # 10:00 to 13:00 is three hours
        {"part": "morning"},  # starts before 12:00 on the venue's clock
    ):
        html = client.get(page, {**month, **filters}).content.decode()
        assert "Pantry shift" in html, filters
    for filters in (
        {"cause": "animals"},
        {"need": "people"},
        {"length": "long"},
        {"part": "evening"},
    ):
        assert "Pantry shift" not in client.get(page, {**month, **filters}).content.decode(), (
            filters
        )


def test_the_form_says_where_length_and_time_of_day_come_from(client, org, coordinator):
    client.force_login(coordinator)
    html = client.get(manage_url("new", org)).content.decode()
    assert "filter the calendar by length" in html and "by time of day" in html


def test_a_cancelled_day_leaves_the_organizations_open_list(client, org, coordinator):
    client.force_login(coordinator)
    client.post(manage_url("new", org), payload())
    event = Event.objects.get()
    client.post(manage_url("cancel", org, pk=event.pk))
    event.refresh_from_db()
    assert event.status == "cancelled" and event.ends_at - event.starts_at == timedelta(hours=3)
    assert "Pantry shift" not in client.get(org.get_absolute_url()).content.decode()
