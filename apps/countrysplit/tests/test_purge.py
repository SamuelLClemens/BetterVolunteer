"""The purge refuses without a fresh backup record and a fresh, successful verify record, before the hold has passed, and when the target no longer matches; with everything in order it removes the Israeli rows from the source, keeps every United States row and a member who also has rows that stay, and only when told to."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from django.core.management.base import CommandError
from django.db import connections

from apps.accounts.models import User
from apps.countrysplit import databases, records
from apps.countrysplit.tests import world
from apps.countrysplit.tests.helpers import (
    backup_record,
    check,
    dump_hash,
    run,
    verify_record,
)
from apps.events.models import Event
from apps.hours.models import HourEntry
from apps.messaging.models import Draft
from apps.orgs.models import Organization

SRC, TGT = databases.SOURCE, databases.TARGET
LONG_AGO = (datetime.now(UTC) - timedelta(days=60)).date().isoformat()


@pytest.fixture
def ready(pair, tmp_path):
    pair.build(SRC)
    people = world.make()
    pair.build(None)
    run("copy", backup_record=backup_record(tmp_path))
    report = check()
    assert report["ok"]
    return people, {
        "backup_record": backup_record(tmp_path),
        "verify_record": verify_record(tmp_path, report),
        "cutover_date": LONG_AGO,
    }


def stale(path):
    data = json.loads(open(path).read())
    data["at"] = (datetime.now(UTC) - timedelta(days=9)).isoformat()
    open(path, "w").write(json.dumps(data))


def test_it_refuses_without_the_records(ready):
    _people, args = ready
    before = dump_hash(SRC)
    for drop in ("backup_record", "verify_record"):
        with pytest.raises(CommandError, match="refusing"):
            run("purge", yes_delete_rows=True, **{k: v for k, v in args.items() if k != drop})
    assert dump_hash(SRC) == before


def test_it_refuses_a_stale_record_a_failed_verify_and_a_wrong_kind(ready, tmp_path):
    _people, args = ready
    before = dump_hash(SRC)
    stale(args["backup_record"])
    with pytest.raises(CommandError, match="older than"):
        run("purge", yes_delete_rows=True, **args)
    args["backup_record"] = backup_record(tmp_path)
    stale(args["verify_record"])
    with pytest.raises(CommandError, match="older than"):
        run("purge", yes_delete_rows=True, **args)
    bad = {**check(), "ok": False, "problems": ["x"]}
    args["verify_record"] = verify_record(tmp_path, bad)
    with pytest.raises(CommandError, match="not a success"):
        run("purge", yes_delete_rows=True, **args)
    args["verify_record"] = args["backup_record"]
    with pytest.raises(CommandError, match="not a countrysplit-verify record"):
        run("purge", yes_delete_rows=True, **args)
    assert dump_hash(SRC) == before


def test_it_refuses_before_the_hold_has_passed(ready):
    _people, args = ready
    before = dump_hash(SRC)
    soon = (datetime.now(UTC) - timedelta(days=5)).date().isoformat()
    with pytest.raises(CommandError, match="the hold runs until"):
        run("purge", yes_delete_rows=True, **{**args, "cutover_date": soon})
    with pytest.raises(CommandError, match="YYYY-MM-DD"):
        run("purge", yes_delete_rows=True, **{**args, "cutover_date": ""})
    assert dump_hash(SRC) == before


def test_it_refuses_when_the_target_no_longer_matches_the_record(ready):
    people, args = ready
    HourEntry.objects.using(TGT).filter(user=people.lonely).update(minutes=7)
    before = dump_hash(SRC)
    with pytest.raises(CommandError, match="no longer matches"):
        run("purge", yes_delete_rows=True, **args)
    assert dump_hash(SRC) == before


def test_without_the_flag_it_only_prints(ready):
    _people, args = ready
    before = dump_hash(SRC)
    out = run("purge", **args)
    assert "nothing deleted" in out and "orgs.organization" in out
    assert dump_hash(SRC) == before


def test_it_removes_the_israeli_rows_and_keeps_everything_else(ready):
    people, args = ready
    us_state = {
        "orgs": set(
            Organization.objects.using(SRC).filter(country="US").values_list("pk", flat=True)
        ),
        "days": set(Event.objects.using(SRC).filter(country="US").values_list("pk", flat=True)),
        "us_hours": set(
            HourEntry.objects.using(SRC).filter(org=people.us.org).values_list("pk", flat=True)
        ),
    }
    out = run("purge", yes_delete_rows=True, **args)
    assert "deleted" in out
    assert not Organization.objects.using(SRC).filter(country="IL").exists()
    assert not Event.objects.using(SRC).filter(country="IL").exists()
    assert not HourEntry.objects.using(SRC).filter(org=people.il.org).exists()
    assert (
        set(Organization.objects.using(SRC).filter(country="US").values_list("pk", flat=True))
        == us_state["orgs"]
    )
    assert (
        set(Event.objects.using(SRC).filter(country="US").values_list("pk", flat=True))
        == us_state["days"]
    )
    assert (
        set(HourEntry.objects.using(SRC).filter(org=people.us.org).values_list("pk", flat=True))
        == us_state["us_hours"]
    )
    # a member who also has rows that stay keeps the account and their own rows; one with only Israeli rows goes
    for kept in (people.dual, people.only, people.visitor):
        assert User.objects.using(SRC).filter(pk=kept.pk).exists()
    assert Draft.objects.using(SRC).filter(author=people.dual).exists()
    assert not User.objects.using(SRC).filter(pk=people.lonely.pk).exists()
    connections[SRC].check_constraints()
    # and the target still holds all of it
    assert Organization.objects.using(TGT).filter(pk=people.il.org.pk).exists()


def test_records_reject_a_missing_or_foreign_file(tmp_path):
    with pytest.raises(CommandError, match="cannot be read"):
        records.read(tmp_path / "nope.json", "countrysplit-backup")
    path = tmp_path / "x.json"
    path.write_text("[1]")
    with pytest.raises(CommandError, match="is not a"):
        records.read(path, "countrysplit-backup")
    records.write(path, "countrysplit-backup", {"restore_checked": False, "objects": []})
    with pytest.raises(CommandError, match="both databases"):
        records.check_backup(path, 2)
