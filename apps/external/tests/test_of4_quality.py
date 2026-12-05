"""OF4: a day listed by two sources, or also posted here by its own nonprofit, shows once; a reader can report a listing (a count only); staff see the active days and the reports per source."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.contrib.admin.sites import site
from django.utils import timezone

from apps.events.tests.conftest import make_day
from apps.external import config, services
from apps.external.models import ExternalDay, ExternalSource

from .test_opportunities import put


@pytest.fixture
def on(monkeypatch, settings):
    settings.BV_COUNTRY = ""
    monkeypatch.setattr(config, "providers_on", lambda: ["nps", "nycparks"])
    monkeypatch.setattr(config, "settings", lambda: replace(config.Settings(), nps_enabled=True))


def twin(source_day, provider, **changes):
    """The same listing again under another source."""
    other, _made = ExternalSource.objects.get_or_create(
        provider=provider,
        defaults={"url": f"https://{provider}.example.org/", "market": "US", "label": provider},
    )
    fields = {
        "source": other,
        "external_id": "twin",
        "title": source_day.title,
        "place": source_day.place,
        "starts_at": source_day.starts_at,
        "ends_at": source_day.ends_at,
        "timezone": "UTC",
        "local_date": source_day.local_date,
        "expires_at": source_day.expires_at,
        "last_seen_at": timezone.now(),
    }
    return ExternalDay.objects.create(**{**fields, **changes})


@pytest.mark.django_db
def test_the_same_day_from_two_sources_shows_once_the_earlier_row_stays(on):
    first = put("US", "nps", "Trail day")
    second = twin(first, "nycparks", title="TRAIL DAY!")
    shown = list(services.listed("US"))
    assert shown == [first] and second.pk not in [d.pk for d in shown]
    assert len(services.upcoming("US")) == 1


@pytest.mark.django_db
def test_a_different_place_or_date_is_not_a_duplicate(on):
    first = put("US", "nps", "Trail day")
    twin(first, "nycparks", place="Other gate")
    assert len(services.upcoming("US")) == 2


@pytest.mark.django_db
def test_a_day_the_nonprofit_also_posted_here_is_left_out(on, org):
    listed = put("US", "nps", "Pantry shift")
    listed.organization = org
    listed.starts_at = timezone.now() + timedelta(days=3)
    listed.local_date = listed.starts_at.date()
    listed.save()
    assert len(services.upcoming("US")) == 1
    make_day(org, title="pantry shift", starts_at=listed.starts_at, timezone="UTC")
    assert len(services.upcoming("US")) == 0


@pytest.mark.django_db
def test_a_report_counts_once_per_press_and_changes_nothing_else(on, client):
    day = put("US", "nps", "Trail day")
    page = client.post(f"/en/listed/{day.pk}/report/", {"next": "/en/find/"})
    assert page.status_code == 302 and page["Location"] == "/en/find/"
    day.refresh_from_db()
    assert day.report_count == 1 and day.status == "active"


@pytest.mark.django_db
def test_a_report_cannot_send_a_reader_to_another_site_and_is_rate_limited(on, client):
    day = put("US", "nps", "Trail day")
    reply = client.post(f"/en/listed/{day.pk}/report/", {"next": "https://evil.example/"})
    assert reply["Location"] == "/"
    for _ in range(6):
        client.post(f"/en/listed/{day.pk}/report/")
    day.refresh_from_db()
    assert day.report_count == 5  # the sixth try in the hour only gets a message


@pytest.mark.django_db
def test_an_unknown_day_answers_404(on, client):
    assert client.post("/en/listed/999999/report/").status_code == 404
    assert client.get("/en/listed/1/report/").status_code == 405


@pytest.mark.django_db
def test_the_card_carries_the_report_button(on, client):
    put("US", "nps", "Trail day")
    client.cookies["bv_market"] = "US"
    html = client.get("/en/find/?tab=opportunities").content.decode()
    assert "Report a problem with this listing" in html


@pytest.mark.django_db
def test_staff_see_active_days_per_source(on, rf, staff_user):
    put("US", "nps", "Trail day")
    admin = site._registry[ExternalSource]
    request = rf.get("/")
    request.user = staff_user
    row = admin.get_queryset(request).get(provider="nps")
    assert admin.active_days(row) == 1
