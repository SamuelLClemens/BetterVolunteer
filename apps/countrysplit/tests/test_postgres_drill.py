"""The same copy on real PostgreSQL, where a counter does not follow an explicit key: opt-in, run only when COUNTRYSPLIT_PG_URI names a throwaway server (docs/OPS.md; the recipe is in the NOTES). Two scratch databases are made on it and dropped again."""

import os
import secrets
from urllib.parse import urlsplit, urlunsplit

import pytest
from django.core.management import call_command

from apps.accounts.models import User
from apps.countrysplit import databases, keys
from apps.countrysplit.tests import world
from apps.countrysplit.tests.conftest import Pin, _forget
from apps.countrysplit.tests.helpers import SOURCE_KEY, TARGET_KEY, backup_record, check, run
from apps.hours.models import HourEntry
from apps.orgs.models import Organization

URI = os.environ.get("COUNTRYSPLIT_PG_URI", "")
pytestmark = pytest.mark.skipif(not URI, reason="COUNTRYSPLIT_PG_URI is not set")


def _with_name(uri, name):
    parts = urlsplit(uri)
    return urlunsplit(parts._replace(path=f"/{name}"))


@pytest.fixture
def pg(monkeypatch, django_db_blocker, db):  # noqa: ARG001
    import psycopg  # noqa: PLC0415

    suffix = secrets.token_hex(3)
    names = {"source": f"split_src_{suffix}", "target": f"split_tgt_{suffix}"}
    with django_db_blocker.unblock():
        with psycopg.connect(URI, autocommit=True) as admin:
            for name in names.values():
                admin.execute(f'CREATE DATABASE "{name}"')
        monkeypatch.setenv(databases.SOURCE_ENV, _with_name(URI, names["source"]))
        monkeypatch.setenv(databases.TARGET_ENV, _with_name(URI, names["target"]))
        monkeypatch.setenv(keys.SOURCE_ENV, SOURCE_KEY)
        monkeypatch.setenv(keys.TARGET_ENV, TARGET_KEY)
        for alias, env in (
            (databases.SOURCE, databases.SOURCE_ENV),
            (databases.TARGET, databases.TARGET_ENV),
        ):
            databases.attach(alias, env)
            Pin.alias = alias
            call_command("migrate", database=alias, verbosity=0)
        yield
        Pin.alias = None
        _forget(databases.SOURCE)
        _forget(databases.TARGET)
        with psycopg.connect(URI, autocommit=True) as admin:
            for name in names.values():
                admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


def test_copy_verify_and_counters_on_postgresql(pg, tmp_path):
    Pin.alias = databases.SOURCE
    people = world.make()
    Pin.alias = None
    record = backup_record(tmp_path)
    run("copy", backup_record=record)
    report = check()
    assert report["ok"], report["problems"]
    assert "written" not in run("copy", backup_record=record)
    # new rows on the target must not reuse a copied key
    Pin.alias = databases.TARGET
    top_org = Organization.objects.order_by("-pk").first().pk
    top_hour = HourEntry.objects.order_by("-pk").first().pk
    fresh_org = Organization.objects.create(name="Newer", slug="newer", country="IL")
    fresh_user = User.objects.create_user("new.member@example.com", country="IL")
    fresh_hour = HourEntry.objects.create(
        user=fresh_user, org=fresh_org, worked_on="2026-01-01", minutes=30
    )
    Pin.alias = None
    assert fresh_org.pk > top_org
    assert fresh_user.pk > max(people.visitor.pk, people.only.pk, people.lonely.pk)
    assert fresh_hour.pk > top_hour
