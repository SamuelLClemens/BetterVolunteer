"""Notice data tests: what Download my data holds, what deleting an account removes, the staff count of the day's email and the draft numbers."""

import json

import pytest
from django.urls import reverse

from apps.accounts import services as accounts
from apps.notify import limits, services
from apps.notify.models import EmailDay, EmailOptOut, Notice, Recipient


def test_the_export_holds_every_notice_and_the_choices(volunteer):
    services.send(
        volunteer.pk, "notes_sent", key="claim:1", org="Example Food Bank", count=1, minutes=60
    )
    services.save_choices(volunteer, {"hours_decided"})
    Recipient.objects.create(user=volunteer, language="he")
    part = accounts.export_data(volunteer)["notices"]
    assert part["email_language"] == "he"
    assert part["email_off_for"] == [
        "connection_asked",
        "correction_decided",
        "day_confirm",
        "day_message",
        "day_reminder",
        "days_open",
        "find_digest",
        "impact_digest",
        "message_received",
        "next_day",
        "notes_sent",
        "response_nudge",
        "role_skill",
        "role_update",
        "spot_opened",
        "status_active",
        "status_fruit",
    ]
    assert [(row["kind"], row["read"], row["facts"]["org"]) for row in part["notices"]] == [
        ("notes_sent", None, "Example Food Bank")
    ]
    json.dumps(part)  # nothing in it is outside JSON


def test_the_export_never_holds_another_members_notices(volunteer, second_volunteer):
    services.send(
        second_volunteer.pk, "notes_sent", key="claim:1", org="Harbour Shelter", count=1, minutes=60
    )
    assert accounts.export_data(volunteer)["notices"]["notices"] == []
    assert "Harbour Shelter" not in json.dumps(accounts.export_data(volunteer))


def test_deleting_the_account_deletes_its_notices_and_choices_only(volunteer, second_volunteer):
    services.send(volunteer.pk, "notes_sent", key="claim:1", org="A", count=1, minutes=60)
    services.send(second_volunteer.pk, "notes_sent", key="claim:1", org="A", count=1, minutes=60)
    services.save_choices(volunteer, set())
    Recipient.objects.create(user=volunteer, language="en")
    EmailDay.objects.create(day="2026-11-03", sent=4)
    volunteer.delete()
    assert not Notice.objects.filter(user_id=volunteer.pk).exists()
    assert not EmailOptOut.objects.exists() and not Recipient.objects.exists()
    assert Notice.objects.filter(user=second_volunteer).count() == 1
    assert EmailDay.objects.get().sent == 4  # the day's count holds no person


def test_the_delete_page_still_works_with_notices(client, volunteer):
    services.send(volunteer.pk, "notes_sent", key="claim:1", org="A", count=1, minutes=60)
    accounts.delete_account(type("Request", (), {"user": volunteer, "session": client.session})())
    assert not Notice.objects.exists()


def test_staff_see_the_days_count_against_the_ceiling(client, django_user_model):
    boss = django_user_model.objects.create_superuser("boss@example.com")
    EmailDay.objects.create(day="2026-11-03", sent=7, skipped=2, failed=1)
    client.force_login(boss)
    page = client.get(reverse("admin:notify_emailday_changelist")).content.decode()
    assert "2026-11-03" in page or "Nov. 3, 2026" in page
    assert ">7<" in page and ">60<" in page and ">53<" in page and ">100<" in page


def test_the_day_count_is_not_for_members_or_visitors(client, volunteer):
    url = reverse("admin:notify_emailday_changelist")
    assert client.get(url).status_code == 302
    client.force_login(volunteer)
    assert (
        client.get(url).status_code == 302
    )  # the admin sends a non-staff login back to its own sign-in
    assert client.post(url).status_code == 302


def test_the_draft_numbers_are_the_founders_to_confirm():
    data = json.loads(limits.SOURCE.read_text(encoding="utf-8"))
    assert next(iter(data)) == "_status" and data["_status"] == "DRAFT: founder to confirm"
    assert limits.limits().emails_per_day == 60 and limits.limits().resend_per_day == 100


def test_the_ceiling_can_never_be_set_above_resends_limit(monkeypatch, tmp_path):
    path = tmp_path / "notify.json"
    path.write_text(
        json.dumps(
            {
                "_status": "x",
                "notice_emails_per_day": 500,
                "resend_free_per_day": 100,
                "notices_shown": 5,
            }
        )
    )
    monkeypatch.setattr(limits, "SOURCE", path)
    limits.limits.cache_clear()
    try:
        assert limits.limits().emails_per_day == 100
    finally:
        limits.limits.cache_clear()
        monkeypatch.undo()
        limits.limits.cache_clear()


@pytest.mark.parametrize(
    "host,expected",
    [(None, "http://127.0.0.1:8770"), ("bettervolunteer.org", "https://bettervolunteer.org")],
)
def test_emailed_links_point_at_the_passkey_host(settings, host, expected):
    settings.WEBAUTHN_RP_ID = host
    assert limits.base_url() == expected
