"""Issuing and checking (PS1): who may hold a credential, what is signed, that the address stays the same, and when the check says valid, expired, withdrawn or invalid."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.credentials import claims, config, issue, jws, keys, verify
from apps.credentials.models import LEVEL, Credential
from apps.quests import minors

from .conftest import make_member

pytestmark = pytest.mark.django_db


def test_a_member_at_level_one_is_offered_the_level(on, us_member):
    found = [(o.kind, o.code) for o in issue.offers(us_member)]
    assert (LEVEL, "1") in found


def test_a_member_without_hours_is_offered_nothing(on, db, django_user_model, org):
    nobody = make_member(django_user_model, "nobody", "US", org, hours=0)
    assert issue.offers(nobody) == []
    with pytest.raises(ValueError):
        issue.issue(nobody, LEVEL, "1")


def test_switch_off_refuses(us_member, key_pair, monkeypatch):
    base = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(base, issue_enabled=False))
    with pytest.raises(ValueError):
        issue.issue(us_member, LEVEL, "1")


def test_a_level_not_reached_is_refused(on, us_member):
    with pytest.raises(ValueError):
        issue.issue(us_member, LEVEL, "3")


def test_issued_credential_verifies_and_names_the_member_only_by_hash(on, us_member, key_pair):
    row = issue.issue(us_member, LEVEL, "1")
    payload = jws.verify(row.jwt, jws.keyring([jws.jwk(key_pair["US"].public_key())]))
    assert payload["iss"] == "https://bettervolunteer.org"
    assert "OpenBadgeCredential" in payload["type"]
    assert payload["credentialSubject"]["type"] == ["AchievementSubject"]
    assert us_member.email not in row.jwt and us_member.email not in str(payload)
    kind, code, _name, hashed, salt = claims.achievement_of(payload, payload["iss"])
    assert (kind, code) == (LEVEL, "1")
    assert hashed == claims.email_hash(us_member.email, salt)
    assert verify.check(row).status == verify.VALID


def test_reissue_keeps_the_address_and_never_duplicates(on, us_member):
    first = issue.issue(us_member, LEVEL, "1")
    second = issue.issue(us_member, LEVEL, "1")
    assert first.token == second.token
    assert Credential.objects.filter(owner=us_member).count() == 1


def test_without_a_key_nothing_is_issued(us_member, monkeypatch, key_pair):
    base = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(base, issue_enabled=True))
    monkeypatch.delenv("BV_CREDENTIAL_KEY_US", raising=False)
    with pytest.raises(keys.NoKey):
        issue.issue(us_member, LEVEL, "1")


def test_an_unreadable_key_is_refused_and_never_logged(us_member, monkeypatch, caplog):
    monkeypatch.setenv(
        "BV_CREDENTIAL_KEY_US",
        "-----BEGIN "
        + "PRIVATE KEY-----\nsecret-text\n-----END "
        + "PRIVATE KEY-----",  # in pieces: not a key
    )
    with pytest.raises(keys.NoKey):
        keys.private_key("US")
    assert "secret-text" not in caplog.text


def test_expired_withdrawn_and_changed_credentials_do_not_check_valid(on, us_member):
    row = issue.issue(us_member, LEVEL, "1")
    row.valid_until = timezone.now() - timedelta(days=1)
    assert verify.check(row).status == verify.EXPIRED
    row.valid_until = timezone.now() + timedelta(days=1)
    row.revoked_at = timezone.now()
    assert verify.check(row).status == verify.REVOKED
    row.revoked_at = None
    row.jwt = row.jwt[:-4] + "AAAA"
    assert verify.check(row).status == verify.INVALID


def test_a_closed_account_is_invalid(on, us_member):
    row = issue.issue(us_member, LEVEL, "1")
    us_member.is_active = False
    us_member.save()
    row.refresh_from_db()
    assert verify.check(row).status == verify.INVALID


def test_a_minor_gets_nothing_while_the_minor_switch_is_off(on, us_member, monkeypatch):
    monkeypatch.setattr(minors, "is_minor", lambda user: True)
    assert issue.may_hold(us_member) is False
    with pytest.raises(ValueError):
        issue.issue(us_member, LEVEL, "1")


def test_a_minor_is_allowed_only_when_the_minor_switch_is_on(on, us_member, monkeypatch):
    monkeypatch.setattr(minors, "is_minor", lambda user: True)
    monkeypatch.setattr(config, "settings", lambda: replace(on, minors_enabled=True))
    assert issue.may_hold(us_member) is True


def test_the_country_comes_from_the_member(on, il_member):
    assert issue.country_of(il_member) == "IL"
    assert issue.issue(il_member, LEVEL, "1").issuer_country == "IL"
