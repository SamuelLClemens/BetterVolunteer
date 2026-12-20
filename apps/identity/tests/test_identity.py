"""Identity checks (slice ID1): nothing leaves while the switch is unset, a bad signature is refused, only the outcome is kept, the provider's session is deleted, an in-person check names the team member."""

import json
import time
import urllib.request

import pytest
from django.apps import apps
from django.test import Client
from django.urls import reverse

from apps.events.models import SignUp
from apps.events.tests.conftest import make_day
from apps.identity import client, config, rules, signing
from apps.identity.models import IdentityCheck
from apps.orgs.services import RuleError

from .conftest import SECRET

pytestmark = pytest.mark.django_db


def _post(body, secret=SECRET, stamp=None):
    stamp = str(int(time.time())) if stamp is None else str(stamp)
    raw = json.dumps(body).encode()
    return Client().post(
        "/identity/webhook/",
        raw,
        content_type="application/json",
        headers={"X-Timestamp": stamp, "X-Signature": signing.sign(secret, stamp, raw)},
    )


def test_unset_switch_sends_nothing_and_changes_nothing(volunteer, monkeypatch):
    monkeypatch.delenv("BV_IDENTITY_PROVIDER", raising=False)
    sent = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: sent.append(a))
    assert not config.provider_on()
    with pytest.raises(client.ProviderError):
        client.create_session(1, "https://x")
    with pytest.raises(RuleError):
        rules.start(volunteer, "https://x")
    assert not rules.needed(volunteer, "cash_benefit")
    web = Client()
    web.force_login(volunteer)
    assert web.get(reverse("identity:index")).status_code == 404
    assert web.post(reverse("identity:start")).status_code == 404
    assert _post({"status": "Approved"}).status_code == 404
    assert sent == []
    assert not IdentityCheck.objects.exists()


def test_start_redirects_to_the_provider_and_asks_nothing_personal(volunteer, provider_on, calls):
    web = Client()
    web.force_login(volunteer)
    page = web.get(reverse("identity:index"))
    assert page.status_code == 200 and config.host() in page["Content-Security-Policy"]
    reply = web.post(reverse("identity:start"))
    assert reply.status_code == 302 and reply["Location"].startswith(config.host() + "/")
    check = IdentityCheck.objects.get()
    assert check.state == "pending" and check.reference == f"sess-{check.pk}"
    assert calls[0][0] == "create" and "@" not in str(calls[0])


def test_other_pages_keep_the_normal_form_action(volunteer, provider_on):
    web = Client()
    web.force_login(volunteer)
    other = web.get("/en/")
    assert config.host() not in other.get("Content-Security-Policy", "")


def test_a_provider_address_outside_its_host_is_refused(volunteer, provider_on, monkeypatch):
    monkeypatch.setattr(
        client, "_call", lambda *a, **k: {"session_id": "s", "url": "https://evil.example/x"}
    )
    with pytest.raises(client.ProviderError):
        client.create_session(1, "https://x")


def test_bad_signature_stale_stamp_and_empty_secret_are_refused(volunteer, provider_on, calls):
    rules.start(volunteer, "https://x")
    body = {"status": "Approved", "session_id": "sess-1", "vendor_data": "1"}
    assert _post(body, secret="wrong").status_code == 403
    assert _post(body, stamp=int(time.time()) - 3600).status_code == 403
    assert not signing.verify("", {"X-Timestamp": "1", "X-Signature": "x"}, b"", 10**12, now=1)
    assert IdentityCheck.objects.get().state == "pending"


def test_approved_keeps_only_the_outcome_and_deletes_the_session(volunteer, provider_on, calls):
    rules.start(volunteer, "https://x", "team_role")
    check = IdentityCheck.objects.get()
    body = {
        "status": "Approved",
        "session_id": check.reference,
        "vendor_data": str(check.pk),
        "decision": {"id_verifications": [{"date_of_birth": "1990-05-01", "full_name": "Made Up"}]},
    }
    assert _post(body).status_code == 200
    check.refresh_from_db()
    assert (check.state, check.over_18, check.moment) == ("verified", True, "team_role")
    assert check.provider_deleted_at is not None and ("delete", check.reference) in calls
    assert rules.is_verified(volunteer) and rules.is_over_18(volunteer)
    assert "1990-05-01" not in json.dumps(
        [f.value_from_object(check) for f in check._meta.fields], default=str
    )
    assert _post(body).status_code == 200  # a repeat changes nothing
    assert calls.count(("delete", check.reference)) == 1


def test_no_birth_date_means_age_not_established_and_declined_is_kept(
    volunteer, provider_on, calls
):
    rules.start(volunteer, "https://x")
    check = IdentityCheck.objects.get()
    _post({"status": "Approved", "session_id": check.reference, "vendor_data": str(check.pk)})
    check.refresh_from_db()
    assert check.state == "verified" and check.over_18 is None and not rules.is_over_18(volunteer)


def test_declined_and_unknown_and_mismatched_calls(volunteer, provider_on, calls):
    rules.start(volunteer, "https://x")
    check = IdentityCheck.objects.get()
    assert (
        _post({"status": "Approved", "session_id": "nope", "vendor_data": "1"}).status_code == 200
    )
    assert (
        _post(
            {"status": "Approved", "session_id": check.reference, "vendor_data": "999"}
        ).status_code
        == 200
    )
    assert _post({"status": "In Progress", "session_id": check.reference}).status_code == 200
    check.refresh_from_db()
    assert check.state == "pending"
    _post({"status": "Declined", "session_id": check.reference, "vendor_data": str(check.pk)})
    check.refresh_from_db()
    assert check.state == "declined" and check.over_18 is None


def test_a_failed_delete_is_retried_by_the_command(volunteer, provider_on, calls, monkeypatch):
    rules.start(volunteer, "https://x")
    check = IdentityCheck.objects.get()

    def fail(session):
        raise client.ProviderError("down")

    monkeypatch.setattr(client, "delete_session", fail)
    rules.finish(
        {"status": "approved", "session_id": check.reference, "vendor_data": str(check.pk)}
    )
    check.refresh_from_db()
    assert check.state == "verified" and check.provider_deleted_at is None
    monkeypatch.setattr(client, "delete_session", lambda session: calls.append(("delete", session)))
    from django.core.management import call_command

    call_command("delete_provider_sessions")
    check.refresh_from_db()
    assert check.provider_deleted_at is not None


def test_the_table_has_no_field_for_a_name_number_or_image():
    names = {f.name for f in apps.get_model("identity", "IdentityCheck")._meta.get_fields()}
    assert names == {
        "id", "user", "method", "state", "over_18", "checked_on", "provider", "reference",
        "moment", "checked_by", "org", "document_type", "provider_deleted_at", "created_at",
    }  # fmt: skip


def test_needed_follows_the_moment_flag_and_stops_once_verified(
    volunteer, provider_on, monkeypatch
):
    assert not rules.needed(volunteer, "team_role")  # the moment's flag is false in the data file
    monkeypatch.setitem(config._data(), "moments", {"team_role": True})
    assert rules.needed(volunteer, "team_role")
    IdentityCheck.objects.create(user=volunteer, method="in_person", state="verified")
    assert not rules.needed(volunteer, "team_role")


def test_a_minor_is_not_checked(volunteer, provider_on, calls, monkeypatch):
    monkeypatch.setattr(rules.minors, "is_minor", lambda user: True)
    with pytest.raises(RuleError):
        rules.start(volunteer, "https://x")
    assert not calls


def test_in_person_check_names_the_team_member(org, owner, coordinator, volunteer, in_person_on):
    SignUp.objects.create(event=make_day(org), user=volunteer)
    made = rules.record_in_person(org, coordinator, volunteer, "passport", True, True)
    assert (made.checked_by, made.org, made.method, made.document_type) == (
        coordinator,
        org,
        "in_person",
        "passport",
    )
    assert rules.is_over_18(volunteer)
    for who, person, doc in (
        (volunteer, owner, "passport"),  # not a team member
        (coordinator, coordinator, "passport"),  # not oneself
        (coordinator, volunteer, "a number 12345"),  # a made-up kind
    ):
        with pytest.raises(RuleError):
            rules.record_in_person(org, who, person, doc, True, True)


def test_in_person_needs_a_volunteer_of_that_team_and_the_switch(
    org, owner, volunteer, rival, in_person_on, monkeypatch
):
    with pytest.raises(RuleError):
        rules.record_in_person(org, owner, volunteer, "passport", True, True)  # never joined a day
    monkeypatch.setattr(config, "in_person_on", lambda: False)
    SignUp.objects.create(event=make_day(org), user=volunteer)
    with pytest.raises(RuleError):
        rules.record_in_person(org, owner, volunteer, "passport", True, True)


def test_team_page_is_404_when_off_and_for_other_teams(
    org, other_org, owner, volunteer, in_person_on, monkeypatch
):
    web = Client()
    web.force_login(owner)
    assert web.get(reverse("identity:team", args=[org.slug])).status_code == 200
    assert web.get(reverse("identity:team", args=[other_org.slug])).status_code == 404
    monkeypatch.setattr(config, "in_person_on", lambda: False)
    assert web.get(reverse("identity:team", args=[org.slug])).status_code == 404


def test_export_lists_outcomes_without_images_or_numbers(volunteer):
    assert __import__("apps.identity.export", fromlist=["export"]).export(volunteer) is None
    IdentityCheck.objects.create(
        user=volunteer,
        method="provider",
        state="verified",
        over_18=True,
        provider="didit",
        reference="s1",
    )
    rows = __import__("apps.identity.export", fromlist=["export"]).export(volunteer)
    assert rows[0]["outcome"] == "verified" and set(rows[0]) >= {"over_18", "provider", "date"}


def test_deleting_the_account_deletes_the_outcomes(volunteer):
    IdentityCheck.objects.create(user=volunteer, method="provider", state="verified")
    volunteer.delete()
    assert not IdentityCheck.objects.exists()
