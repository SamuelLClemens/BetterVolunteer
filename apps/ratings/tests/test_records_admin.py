"""RT1 admin: staff hear appeals here. Only a record whose volunteer asked for a review is listed (and nothing while the switch is off), only superusers open it, one decision with a reason is final, and nothing is added or deleted."""

import pytest
from django.contrib.admin.models import CHANGE, LogEntry
from django.urls import reverse

from apps.notify.kinds import APPEAL_DECIDED
from apps.notify.models import Notice
from apps.ratings import answering, config
from apps.ratings.models import VolunteerRecord

from .conftest import SENTENCE, make_record

pytestmark = pytest.mark.django_db


def admin_url(name, *args):
    return reverse(f"admin:ratings_volunteerrecord_{name}", args=args)


@pytest.fixture
def superuser(django_user_model):
    return django_user_model.objects.create_user(
        "sol@example.com", display_name="Sol", is_staff=True, is_superuser=True
    )


@pytest.fixture
def appealed(rt_on, served, org, coordinator, volunteer):
    """A red flag the volunteer answered and asked staff to review."""
    record = make_record(org, volunteer, coordinator, reason="lateness", reply=SENTENCE)
    answering.appeal(volunteer, record)
    return record


def test_the_list_holds_only_requests_for_a_review(
    client, superuser, appealed, org, coordinator, volunteer
):
    make_record(org, volunteer, coordinator, reason="no_show")  # nobody asked for a review of this
    client.force_login(superuser)
    text = client.get(admin_url("changelist")).content.decode()
    assert "Repeated lateness" in text and "Waiting for staff" in text
    assert "A no-show without notice" not in text


def test_the_list_is_empty_while_the_switch_is_off(client, superuser, appealed, monkeypatch):
    monkeypatch.setattr(config, "volunteer_ratings_enabled", lambda: False)
    client.force_login(superuser)
    assert "Repeated lateness" not in client.get(admin_url("changelist")).content.decode()


def test_only_superusers_open_it(client, appealed, django_user_model):
    assert client.get(admin_url("changelist")).status_code == 302  # sign in first
    plain = django_user_model.objects.create_user("staff2@example.com", is_staff=True)
    client.force_login(plain)
    assert client.get(admin_url("changelist")).status_code == 403
    assert client.get(admin_url("change", appealed.pk)).status_code == 403


def test_a_superuser_decides_once_with_a_reason_and_the_volunteer_is_told(
    client, superuser, appealed, volunteer
):
    client.force_login(superuser)
    page = client.get(admin_url("change", appealed.pk))
    assert page.status_code == 200 and SENTENCE in page.content.decode()
    client.post(admin_url("change", appealed.pk), {"decision": "removed", "decision_note": "  "})
    appealed.refresh_from_db()
    assert appealed.decision == ""  # no reason, no decision
    done = client.post(
        admin_url("change", appealed.pk),
        {"decision": "removed", "decision_note": "Not enough to stand."},
    )
    assert done.status_code == 302
    appealed.refresh_from_db()
    assert (appealed.decision, appealed.decided_by) == ("removed", superuser)
    assert appealed.decision_note == "Not enough to stand."
    assert Notice.objects.filter(user=volunteer, kind=APPEAL_DECIDED).count() == 1
    client.post(
        admin_url("change", appealed.pk),
        {"decision": "upheld", "decision_note": "Changed my mind."},
    )
    appealed.refresh_from_db()
    assert appealed.decision == "removed"  # one decision, and it is final


def test_nothing_is_added_or_deleted_here(client, superuser, appealed):
    client.force_login(superuser)
    assert client.get(admin_url("add")).status_code == 403
    assert client.get(admin_url("delete", appealed.pk)).status_code == 403
    assert client.post(admin_url("delete", appealed.pk), {"post": "yes"}).status_code == 403
    assert VolunteerRecord.objects.filter(pk=appealed.pk).exists()


def test_the_admin_change_log_records_who_decided(client, superuser, appealed):
    client.force_login(superuser)
    client.post(
        admin_url("change", appealed.pk),
        {"decision": "upheld", "decision_note": "The dates match."},
    )
    entry = LogEntry.objects.get(object_id=str(appealed.pk), action_flag=CHANGE)
    assert entry.user == superuser and "Decision note" in entry.get_change_message()
