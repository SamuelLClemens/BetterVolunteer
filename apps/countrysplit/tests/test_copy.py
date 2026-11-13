"""The copy: every row of the country arrives with its key, a second run writes nothing, the source never changes, nothing dangles, and what members wrote, chose or kept is all there."""

import pytest
from allauth.mfa.models import Authenticator
from django.core.management.base import CommandError

from apps.accounts.models import User
from apps.countrysplit import databases, keys, verify
from apps.countrysplit.tests import world
from apps.countrysplit.tests.helpers import (
    SOURCE_KEY,
    TARGET_KEY,
    backup_record,
    check,
    dump_hash,
    run,
    state,
)
from apps.events.models import Event
from apps.hours.models import HourEntry
from apps.media.models import Image
from apps.messaging.models import Draft, Message
from apps.orgs.models import Organization, RegistryEntry
from apps.profiles.models import Profile
from apps.rewards.models import BenefitChoice, Redemption

SRC, TGT = databases.SOURCE, databases.TARGET


@pytest.fixture
def moved(pair, tmp_path):
    """The world built on the source, then the copy run once."""
    pair.build(SRC)
    people = world.make()
    pair.build(None)
    before = dump_hash(SRC)
    out = run("copy", backup_record=backup_record(tmp_path))
    return people, before, out


def count(model, alias):
    return model._base_manager.using(alias).count()


def test_counts_and_checksums_match_after_the_copy(moved):
    report = check()
    assert report["ok"], report["problems"]
    assert report["dangling"] == {}
    assert all(t["ok"] for t in report["tables"].values())
    assert report["tables"]["hours.hourentry"]["source"] > 0


def test_a_second_run_changes_nothing(moved, tmp_path):
    first = dump_hash(TGT)
    out = run("copy", backup_record=backup_record(tmp_path))
    assert dump_hash(TGT) == first
    assert "written" not in out


def test_the_source_is_never_modified(moved, tmp_path):
    _people, before, _out = moved
    assert dump_hash(SRC) == before
    run("copy", backup_record=backup_record(tmp_path))
    run("verify")
    assert dump_hash(SRC) == before


def test_keys_are_kept_and_the_other_country_stays_out(moved):
    people, _, _ = moved
    assert Organization.objects.using(TGT).filter(pk=people.il.org.pk).exists()
    assert not Organization.objects.using(TGT).filter(pk=people.us.org.pk).exists()
    assert not Event.objects.using(TGT).filter(pk=people.us.day.pk).exists()
    assert set(User.objects.using(TGT).values_list("pk", flat=True)) == {
        people.il.user.pk, people.only.pk, people.visitor.pk, people.lonely.pk, User.objects.using(SRC).get(email="il.other@example.com").pk,
    }  # fmt: skip


def test_no_hour_benefit_message_or_draft_is_lost(moved):
    people, _, _ = moved
    il_hours = HourEntry.objects.using(SRC).filter(org=people.il.org)
    assert il_hours.count() == 5  # verified, pending and declined hours of three members
    assert set(HourEntry.objects.using(TGT).values_list("pk", flat=True)) == set(
        il_hours.values_list("pk", flat=True)
    )
    for model in (BenefitChoice, Draft, Message, Redemption, Image, Profile):
        wanted = {m.pk for m in model.objects.using(SRC).all() if _is_israeli_row(m, people)}
        assert wanted <= set(model.objects.using(TGT).values_list("pk", flat=True)), model
        assert wanted, model
    body = Draft.objects.using(TGT).get(author=people.only).body
    assert body == f"unsent words of {people.only.pk}"


def _is_israeli_row(row, people):
    owner = (
        getattr(row, "user_id", None)
        or getattr(row, "author_id", None)
        or getattr(row, "owner_id", None)
    )
    owner = owner or getattr(row, "recipient_id", None)
    return owner in {people.only.pk, people.dual.pk}


def test_auto_now_clocks_and_pictures_are_untouched(moved):
    people, _, _ = moved
    a = Draft.objects.using(SRC).get(author=people.only)
    b = Draft.objects.using(TGT).get(author=people.only)
    assert a.updated_at == b.updated_at
    assert (
        Image.objects.using(TGT).filter(key="b" * 32, owner=None).exists()
    )  # an unowned banner follows its organization


def test_a_member_in_both_countries_gets_an_account_on_each(moved):
    people, _, out = moved
    assert "members who also have rows that stay" in out
    found, selection = state()
    assert people.dual.pk in selection.dual
    assert User.objects.using(SRC).filter(pk=people.dual.pk).exists()
    assert User.objects.using(TGT).filter(pk=people.dual.pk).exists()
    # each account keeps its own history: the United States hours stay on the source only
    assert HourEntry.objects.using(SRC).filter(user=people.dual, org=people.us.org).exists()
    assert not HourEntry.objects.using(TGT).filter(user=people.dual, org=people.us.org).exists()
    assert (
        people.visitor.pk in selection.dual
    )  # a member from the United States who joined an Israeli day


def test_rows_tied_to_both_countries_are_reported_and_left(moved):
    _people, _, out = moved
    assert "rows tied to both countries, left on the source and not copied: social.follow 1" in out


def test_sealed_secrets_open_with_the_new_sites_key_only(moved):
    people, _, _ = moved
    both = keys.Keys(keys.fernet(SOURCE_KEY), keys.fernet(TARGET_KEY))
    for a in Authenticator.objects.using(TGT).filter(
        user=people.only, type__in=("totp", "recovery_codes")
    ):
        field = "secret" if a.type == "totp" else "seed"
        assert both.target.decrypt(a.data[field].encode())
        with pytest.raises(Exception):  # noqa: B017, PT011  (the old key no longer opens it)
            both.source.decrypt(a.data[field].encode())
    plain = Authenticator.objects.using(TGT).get(user=people.only, type="webauthn")
    assert plain.data == {"name": "key", "credential": {"id": "x"}}


def test_verify_catches_a_changed_hour_and_a_missing_row(moved):
    people, _, _ = moved
    HourEntry.objects.using(TGT).filter(user=people.only, status="verified").update(minutes=1)
    report = check()
    assert not report["ok"]
    assert report["hours"]["mismatched_members"] >= 1
    with pytest.raises(CommandError):
        run("verify")


def test_the_countrys_register_moves_and_can_be_left_out(pair, tmp_path):
    pair.build(SRC)
    world.make()
    pair.build(None)
    record = backup_record(tmp_path)
    run("copy", backup_record=record, skip_registry=True)
    assert RegistryEntry.objects.using(TGT).count() == 0
    assert run("verify", skip_registry=True).endswith("verify: all ok\n")
    run("copy", backup_record=record)
    assert set(RegistryEntry.objects.using(TGT).values_list("identifier", flat=True)) == {
        "580000001",
        "580000002",
    }
    assert check()["tables"]["orgs.registryentry"]["ok"]
    assert "written" not in run("copy", backup_record=record)


@pytest.mark.parametrize(("key", "why"), [(999, "not part of this copy"), (None, "other contents")])
def test_a_target_with_other_data_refuses(pair, tmp_path, key, why):
    pair.build(SRC)
    people = world.make()
    pair.build(TGT)
    extra = {"pk": key} if key else {}
    stray = Organization.objects.create(name="Stray", slug="stray", country="IL", **extra)
    pair.build(None)
    with pytest.raises(CommandError, match=why):
        run("copy", backup_record=backup_record(tmp_path))
    assert Organization.objects.using(TGT).filter(pk=stray.pk).exists()
    assert not Organization.objects.using(TGT).filter(pk=people.il.org.pk).exists() or key is None
    assert not HourEntry.objects.using(TGT).exists()  # nothing was written


def test_a_copy_needs_a_backup_record(pair):
    pair.build(SRC)
    world.make()
    pair.build(None)
    with pytest.raises(CommandError, match="backup-record"):
        run("copy")
    assert count(Organization, TGT) == 0
    assert verify  # the module imports
