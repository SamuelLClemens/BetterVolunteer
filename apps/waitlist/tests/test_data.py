"""Data tests: unconfirmed entries are purged after the retention days and nothing else is, the public count shows from 25 confirmed entries, the consent wording is pinned to its version, and an account's row is exported and goes with the account."""

import hashlib
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts import services as accounts
from apps.waitlist import config, forms, services
from apps.waitlist.models import Entry

from .conftest import JOIN, sign_up

WORDING = {
    "1": "87f989f0962173f2"
}  # consent_version -> the first 16 hex digits of the wording's sha-256


def make(email, **over):
    now = timezone.now()
    defaults = {
        "door": "member",
        "country": "IL",
        "language": "en",
        "consent_version": "1",
        "consent_at": now,
    }
    return Entry.objects.create(email=email, **{**defaults, **over})


@pytest.mark.django_db
def test_unconfirmed_entries_are_purged_after_the_retention_days(client):
    old = timezone.now() - timedelta(days=config.settings().purge_unconfirmed_days + 1)
    for email in ("stale@example.com", "kept-confirmed@example.com", "recent@example.com"):
        make(email)
    Entry.objects.filter(email__in=["stale@example.com", "kept-confirmed@example.com"]).update(
        created_at=old
    )
    Entry.objects.filter(email="kept-confirmed@example.com").update(confirmed_at=old)
    assert services.purge() == 1
    assert set(Entry.objects.values_list("email", flat=True)) == {
        "kept-confirmed@example.com",
        "recent@example.com",
    }


@pytest.mark.django_db
def test_the_next_join_runs_the_purge_and_touches_only_waiting_list_rows(client, member, invited):
    from apps.accounts.models import Invitation, User

    make("stale@example.com")
    Entry.objects.update(created_at=timezone.now() - timedelta(days=40))
    sign_up(client, "new@example.com")
    assert list(Entry.objects.values_list("email", flat=True)) == ["new@example.com"]
    assert (
        Invitation.objects.filter(email=invited).exists()
        and User.objects.filter(pk=member.pk).exists()
    )


@pytest.mark.django_db
def test_the_public_count_by_door_shows_from_the_threshold_and_counts_only_confirmed(client):
    threshold = config.settings().public_count_from
    for n in range(threshold - 1):
        make(f"v{n}@example.com", confirmed_at=timezone.now())
    make("waiting@example.com")  # unconfirmed: never counted
    assert (
        services.public_counts() is None
        and b"people are on the list" not in client.get(JOIN).content
    )
    make("biz@example.com", door="business", confirmed_at=timezone.now())
    counts = services.public_counts()
    assert counts["total"] == threshold and dict(counts["doors"]) == {
        "Volunteer": threshold - 1,
        "Nonprofit": 0,
        "Business": 1,
    }
    html = client.get(JOIN).content.decode()
    assert f"{threshold} people are on the list" in html and "waiting@example.com" not in html


@pytest.mark.django_db
def test_the_consent_wording_is_pinned_to_its_version():
    version = config.settings().consent_version
    digest = hashlib.sha256(str(forms.CONSENT).encode()).hexdigest()[:16]
    assert WORDING.get(version) == digest, (
        f"the consent wording changed (digest {digest}): raise consent_version in data/waitlist.json "
        f"and add its digest to WORDING here, so people who agreed to the old words stay on record"
    )


def test_the_numbers_file_is_marked_as_a_draft_first():
    first = config.SOURCE.read_text(encoding="utf-8").splitlines()[1].strip()
    assert first.startswith('"_status": "DRAFT: founder to confirm"')


@pytest.mark.django_db
def test_an_account_made_for_a_listed_address_marks_the_row_joined(client, django_user_model):
    sign_up(client)
    user = django_user_model.objects.create_user("ada@example.com")
    entry = Entry.objects.get()
    assert entry.user == user and entry.joined_at


@pytest.mark.django_db
def test_the_row_is_in_the_data_export_and_goes_with_the_account(client, django_user_model):
    user = django_user_model.objects.create_user("ada@example.com")
    sign_up(client)
    assert Entry.objects.get().user == user
    part = accounts.export_data(user)["waiting_list"]
    assert part["email"] == "ada@example.com" and part["consent_wording_version"] == "1"
    user.delete()
    assert not Entry.objects.exists()


@pytest.mark.django_db
def test_an_account_without_a_row_exports_nothing(django_user_model):
    assert (
        accounts.export_data(django_user_model.objects.create_user("ada@example.com"))[
            "waiting_list"
        ]
        is None
    )
