"""What surrounds the journal (JR1): "one year ago" including the leap-day cases, reports about an entry's words, the admin that registers only the reports and the no-photos marks, the data export, and the connections' memories in the calm list."""

from datetime import UTC, date, datetime, timedelta

import pytest
from django.contrib import admin
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services as accounts
from apps.belonging import calm
from apps.memories import moderation, reporting, services, year_ago
from apps.memories.models import Entry, EntryReport, NoPhotos, Photo

from .conftest import connect

pytestmark = pytest.mark.django_db


def written(user, when, body="Old"):
    entry = services.create(user, body)
    Entry.objects.filter(pk=entry.pk).update(created_at=when)
    return entry


def at(year, month, day):
    return datetime(year, month, day, 12, 0, tzinfo=UTC)


# one year ago


@pytest.mark.parametrize(
    ("today", "expected"),
    [
        (date(2026, 6, 11), [date(2025, 6, 11)]),
        (date(2024, 2, 29), [date(2023, 2, 28)]),
        (date(2025, 2, 28), [date(2024, 2, 28), date(2024, 2, 29)]),
        (date(2026, 2, 28), [date(2025, 2, 28)]),
        (date(2025, 3, 1), [date(2024, 3, 1)]),
    ],
)
def test_the_dates_that_count_as_a_year_ago(today, expected):
    assert year_ago.dates_for(today) == expected


def test_a_year_ago_shows_my_old_entry_only(year_on, volunteer, second_volunteer):
    mine = written(volunteer, at(2025, 6, 11))
    written(volunteer, at(2025, 6, 12), "Another day")
    written(second_volunteer, at(2025, 6, 11), "Not mine")
    assert year_ago.entries_for(volunteer, date(2026, 6, 11)) == [mine]


def test_a_leap_day_entry_shows_on_28_february_a_year_later(year_on, volunteer):
    leap = written(volunteer, at(2024, 2, 29))
    normal = written(volunteer, at(2024, 2, 28))
    found = year_ago.entries_for(volunteer, date(2025, 2, 28))
    assert set(found) == {leap, normal}


def test_on_29_february_the_entries_of_28_february_show(year_on, volunteer):
    entry = written(volunteer, at(2023, 2, 28))
    assert year_ago.entries_for(volunteer, date(2024, 2, 29)) == [entry]


def test_the_year_ago_list_is_capped(year_on, volunteer, monkeypatch):
    monkeypatch.setattr("apps.memories.config.year_ago_max_items", lambda: 2)
    for number in range(4):
        written(volunteer, at(2025, 6, 11), f"Entry {number}")
    assert len(year_ago.entries_for(volunteer, date(2026, 6, 11))) == 2


def test_the_home_card_shows_the_entry_to_its_author(client, year_on, volunteer):
    written(volunteer, timezone.now() - timedelta(days=365), "A year back")
    client.force_login(volunteer)
    assert "A year back" in client.get(reverse("home:index")).content.decode()


def test_the_home_card_shows_to_the_author_only(client, year_on, volunteer, second_volunteer):
    written(volunteer, timezone.now() - timedelta(days=365), "A year back")
    client.force_login(second_volunteer)
    assert "A year back" not in client.get(reverse("home:index")).content.decode()


def test_the_home_card_is_absent_while_its_switch_is_off(client, journal_on, volunteer):
    written(volunteer, timezone.now() - timedelta(days=365), "A year back")
    client.force_login(volunteer)
    assert "A year back" not in client.get(reverse("home:index")).content.decode()


# reports


@pytest.fixture
def public_entry(sharing_on, volunteer):
    entry = services.create(volunteer, "Public words")
    services.share(entry, "public")
    return entry


def reason():
    from apps.safety import config

    return next(iter(config.settings().reasons))


def test_a_member_reports_a_shared_entry_once(public_entry, second_volunteer):
    assert reporting.file(second_volunteer, public_entry, reason(), "note") is True
    assert reporting.file(second_volunteer, public_entry, reason()) is False
    assert EntryReport.objects.count() == 1


def test_my_own_entry_is_not_reported(public_entry, volunteer):
    assert reporting.file(volunteer, public_entry, reason()) is False


def test_an_entry_the_reporter_cannot_see_is_not_recorded(sharing_on, volunteer, second_volunteer):
    entry = services.create(volunteer, "Only me")
    assert reporting.file(second_volunteer, entry, reason()) is False
    assert not EntryReport.objects.exists()


def test_an_unknown_reason_is_refused(public_entry, second_volunteer):
    with pytest.raises(reporting.Refused):
        reporting.file(second_volunteer, public_entry, "because")


def test_the_daily_limit_holds(public_entry, second_volunteer, monkeypatch):
    monkeypatch.setattr(
        "apps.safety.config.settings",
        lambda: type("S", (), {"reasons": {"spam": "Spam"}, "reports_per_day": 0})(),
    )
    with pytest.raises(reporting.TooMany):
        reporting.file(second_volunteer, public_entry, "spam")


def test_the_report_page_ends_on_the_same_thanks_for_a_missing_entry(
    client, sharing_on, second_volunteer
):
    client.force_login(second_volunteer)
    from django.urls import reverse

    response = client.post(
        reverse("memories:report", args=[9999]), {"reason": reason(), "note": ""}
    )
    assert response.status_code == 302 and response["Location"] == reverse("safety:thanks")


def test_hiding_closes_the_entry_to_others_and_settles_reports(
    public_entry, second_volunteer, volunteer, staff_user
):
    from apps.memories import rules

    reporting.file(second_volunteer, public_entry, reason())
    report = EntryReport.objects.get()
    moderation.hide_entry(report, staff_user)
    public_entry.refresh_from_db()
    report.refresh_from_db()
    assert public_entry.hidden and report.outcome == "hidden"
    assert not rules.may_view(second_volunteer, public_entry)
    assert rules.may_view(volunteer, public_entry)


def test_reviewed_settles_one_report_without_hiding(public_entry, second_volunteer, staff_user):
    reporting.file(second_volunteer, public_entry, reason())
    report = EntryReport.objects.get()
    moderation.reviewed(report, staff_user)
    public_entry.refresh_from_db()
    report.refresh_from_db()
    assert not public_entry.hidden and report.outcome == "reviewed"


# the admin and the export


def test_the_admin_registers_only_the_reports_and_the_no_photos_marks():
    assert admin.site.is_registered(EntryReport) and admin.site.is_registered(NoPhotos)
    assert not admin.site.is_registered(Entry) and not admin.site.is_registered(Photo)


def test_the_export_holds_my_entries_and_no_one_elses(
    journal_on, volunteer, second_volunteer, vera_day
):
    services.create(volunteer, "Vera's words", day_id=vera_day.pk)
    services.create(second_volunteer, "Walt's words")
    text = repr(accounts.export_data(volunteer)) if hasattr(accounts, "export_data") else ""
    assert "Vera's words" in text and "Walt's words" not in text


def test_the_export_is_empty_for_a_member_who_wrote_nothing(volunteer):
    from apps.memories.export import export

    assert export(volunteer) is None


# the calm list


def calm_text(viewer):
    return " ".join(item.text for item in calm.build(viewer, "US").entries)


def test_a_connections_shared_memory_shows_in_calm(sharing_on, volunteer, second_volunteer):
    connect(volunteer, second_volunteer)
    entry = services.create(second_volunteer, "Walt remembers the coats")
    services.share(entry, "connections")
    assert "Walt remembers the coats" in calm_text(volunteer)


def test_calm_never_shows_only_me_hidden_or_a_stranger(
    sharing_on, volunteer, second_volunteer, stranger
):
    connect(volunteer, second_volunteer)
    only_me = services.create(second_volunteer, "Secret thoughts")
    hidden = services.create(second_volunteer, "Hidden thoughts")
    services.share(hidden, "connections")
    Entry.objects.filter(pk=hidden.pk).update(hidden_at=timezone.now())
    public = services.create(stranger, "Stranger public words")
    services.share(public, "public")
    text = calm_text(volunteer)
    assert only_me.body not in text and hidden.body not in text and public.body not in text


def test_calm_shows_no_memories_while_sharing_is_off(journal_on, volunteer, second_volunteer):
    connect(volunteer, second_volunteer)
    services.create(second_volunteer, "Quiet words")
    assert calm_text(volunteer) == ""
