"""Fixtures of the split tests: two real SQLite databases made from one migrated template (never the repository's own database), registered from environment variable NAMES exactly as the command registers them, and a router that points the ordinary model API at whichever one a test is building rows in."""

import shutil

import pytest
from django import db
from django.core.management import call_command
from django.db import connections

from apps.countrysplit import databases, keys
from apps.countrysplit.tests.helpers import SOURCE_KEY, TARGET_KEY


class Pin:
    """Database router: every read and write goes to `Pin.alias` (the default database while it is None)."""

    alias = None

    def db_for_read(self, model, **hints):
        return Pin.alias

    db_for_write = db_for_read

    def allow_relation(self, a, b, **hints):
        return True

    def allow_migrate(self, alias, app_label, **hints):
        return Pin.alias is None or alias == Pin.alias


@pytest.fixture(autouse=True)
def _router(monkeypatch):
    monkeypatch.setattr(db.router, "_routers", [Pin()])
    db.router.__dict__.pop("routers", None)
    yield
    Pin.alias = None
    db.router.__dict__.pop("routers", None)


class Pair:
    """The two databases of one test: `build()` points the ordinary model API at one of them."""

    def __init__(self):
        self.src, self.tgt = databases.SOURCE, databases.TARGET

    def build(self, alias):
        Pin.alias = alias
        return alias


def _forget(alias):
    if alias in connections.databases:
        connections[alias].close()
        connections.databases.pop(alias, None)
        if hasattr(connections._connections, alias):
            delattr(connections._connections, alias)


@pytest.fixture(scope="session")
def template(tmp_path_factory, django_db_blocker, monkeypatch_session):
    path = tmp_path_factory.mktemp("split") / "template.sqlite3"
    monkeypatch_session.setenv("COUNTRYSPLIT_TEMPLATE_URL", f"sqlite:///{path}")
    with django_db_blocker.unblock():
        databases.attach("split_template", "COUNTRYSPLIT_TEMPLATE_URL")
        Pin.alias = "split_template"
        db.router.__dict__.pop("routers", None)
        db.router._routers = [Pin()]
        try:
            call_command("migrate", database="split_template", verbosity=0)
        finally:
            Pin.alias = None
            _forget("split_template")
    return path


@pytest.fixture(scope="session")
def monkeypatch_session():
    with pytest.MonkeyPatch.context() as patch:
        yield patch


@pytest.fixture
def pair(template, tmp_path, monkeypatch, django_db_blocker, db):  # noqa: ARG001  (`db` keeps the default connection on pytest's test database)
    for name, env in (("source", databases.SOURCE_ENV), ("target", databases.TARGET_ENV)):
        path = tmp_path / f"{name}.sqlite3"
        shutil.copy(template, path)
        monkeypatch.setenv(env, f"sqlite:///{path}")
    monkeypatch.setenv(keys.SOURCE_ENV, SOURCE_KEY)
    monkeypatch.setenv(keys.TARGET_ENV, TARGET_KEY)
    with django_db_blocker.unblock():
        databases.attach(databases.SOURCE, databases.SOURCE_ENV)
        databases.attach(databases.TARGET, databases.TARGET_ENV)
        yield Pair()
        Pin.alias = None
        _forget(databases.SOURCE)
        _forget(databases.TARGET)
