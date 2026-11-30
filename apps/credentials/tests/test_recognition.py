"""Cross-country recognition (PS1), proved with two instances: a credential issued by the Israeli deploy (its own key, under BV_COUNTRY=IL) is shown to the American deploy (only the Israeli public key, no private key and no call to the other site) and unlocks the visiting tier there. Also every way a credential must be refused."""

from dataclasses import replace
from datetime import timedelta

import pytest
from allauth.account.models import EmailAddress
from django.utils import timezone

from apps.credentials import claims, config, issue, jws, recognition
from apps.credentials.models import LEVEL, Recognised
from apps.quests import minors

from .conftest import make_member

pytestmark = pytest.mark.django_db


@pytest.fixture
def israeli_text(on, il_member):
    """The text of a level 1 credential issued by the Israeli instance."""
    row = issue.issue(il_member, LEVEL, "1")
    return row.jwt


@pytest.fixture
def american_instance(monkeypatch, us_member):
    """The American deploy afterwards: no Israeli private key here, the American member's second verified address is the one the credential names."""
    monkeypatch.delenv("BV_CREDENTIAL_KEY_IL", raising=False)
    EmailAddress.objects.create(
        user=us_member, email="ilan@example.com", verified=True, primary=False
    )
    return us_member


def test_an_israeli_credential_unlocks_the_visiting_tier_in_the_us(
    israeli_text, american_instance, on
):
    assert recognition.visiting(american_instance).unlocked is False
    row = recognition.recognise(american_instance, israeli_text)
    assert (row.kind, row.level, row.issuer_country) == (LEVEL, 1, "IL")
    result = recognition.visiting(american_instance)
    assert result.unlocked is True
    assert (result.level, result.held) == (on.visiting_level, 1)


def test_the_facts_kept_never_include_the_text_or_the_email(israeli_text, american_instance):
    row = recognition.recognise(american_instance, israeli_text)
    kept = " ".join(str(getattr(row, f.name)) for f in row._meta.fields)
    assert israeli_text not in kept and "ilan@example.com" not in kept


def test_an_unverified_address_does_not_count(israeli_text, american_instance):
    EmailAddress.objects.filter(user=american_instance).update(verified=False)
    with pytest.raises(recognition.Refused):
        recognition.recognise(american_instance, israeli_text)


def test_someone_else_cannot_use_it(israeli_text, american_instance, django_user_model, org):
    other = make_member(django_user_model, "olga", "US", org)
    with pytest.raises(recognition.Refused):
        recognition.recognise(other, israeli_text)


def test_a_second_member_cannot_reuse_it(israeli_text, american_instance, django_user_model, org):
    recognition.recognise(american_instance, israeli_text)
    other = make_member(django_user_model, "olga", "US", org)
    EmailAddress.objects.filter(email="ilan@example.com").update(
        user=other
    )  # the address moves to another account
    with pytest.raises(recognition.Refused):
        recognition.recognise(other, israeli_text)


def test_presenting_twice_keeps_one_row(israeli_text, american_instance):
    recognition.recognise(american_instance, israeli_text)
    recognition.recognise(american_instance, israeli_text)
    assert Recognised.objects.count() == 1


def test_the_own_countrys_credential_is_refused(on, us_member):
    own = issue.issue(us_member, LEVEL, "1")
    with pytest.raises(recognition.Refused):
        recognition.recognise(us_member, own.jwt)


def test_a_changed_signature_is_refused(israeli_text, american_instance):
    with pytest.raises(recognition.Refused):
        recognition.recognise(american_instance, israeli_text[:-6] + "AAAAAA")


def test_a_credential_signed_with_another_key_is_refused(israeli_text, american_instance):
    forged = jws.sign(_payload(israeli_text), jws.generate_key())
    with pytest.raises(recognition.Refused):
        recognition.recognise(american_instance, forged)


def _payload(text):
    import json

    return json.loads(jws.b64d(text.split(".")[1]))


def test_an_expired_credential_is_refused(on, il_member, key_pair, american_instance, monkeypatch):
    payload = _payload_for_il(il_member, on, key_pair, monkeypatch, expired=True)
    with pytest.raises(recognition.Refused):
        recognition.recognise(american_instance, jws.sign(payload, key_pair["IL"]))


def _payload_for_il(member, on, key_pair, monkeypatch, expired=False, kind=LEVEL, code="1"):
    now = timezone.now()
    until = now - timedelta(days=1) if expired else now + timedelta(days=30)
    salt = "c2FsdA"
    payload = claims.build(
        issuer=on.issuers["IL"].id,
        issuer_name="Better Volunteer (IL)",
        address=on.issuers["IL"].id + "/credentials/c/abc",
        kind=kind,
        code=code,
        name="x",
        description="x",
        email="ilan@example.com",
        salt=salt,
        issued_at=now - timedelta(days=2),
        valid_until=until,
    )
    return payload


def test_an_unknown_kind_or_level_is_refused(
    on, il_member, key_pair, american_instance, monkeypatch
):
    for kind, code in (("other", "1"), (LEVEL, "99"), (LEVEL, "x")):
        payload = _payload_for_il(il_member, on, key_pair, monkeypatch, kind=kind, code=code)
        with pytest.raises(recognition.Refused):
            recognition.recognise(american_instance, jws.sign(payload, key_pair["IL"]))


@pytest.mark.parametrize("text", ["", "abc", "a.b.c", "x" * 50])
def test_junk_is_refused(american_instance, on, text):
    with pytest.raises(recognition.Refused):
        recognition.recognise(american_instance, text)


def test_switch_off_refuses_and_locks(israeli_text, american_instance, monkeypatch):
    base = config.settings()
    monkeypatch.setattr(config, "settings", lambda: replace(base, recognition_enabled=False))
    with pytest.raises(recognition.Refused):
        recognition.recognise(american_instance, israeli_text)
    assert recognition.visiting(american_instance).unlocked is False


def test_a_minor_never_unlocks_while_the_minor_switch_is_off(
    israeli_text, american_instance, monkeypatch
):
    recognition.recognise(american_instance, israeli_text)
    monkeypatch.setattr(minors, "is_minor", lambda user: True)
    assert recognition.visiting(american_instance).unlocked is False


def test_a_recognised_credential_lapses_with_its_expiry(israeli_text, american_instance):
    row = recognition.recognise(american_instance, israeli_text)
    row.valid_until = timezone.now() - timedelta(seconds=1)
    row.save()
    assert recognition.visiting(american_instance).unlocked is False
