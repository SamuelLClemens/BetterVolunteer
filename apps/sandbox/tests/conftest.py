"""Fixtures for the sandbox tests: `sandbox` turns the sandbox on for one test (setting, host, address map, middleware, Outbox mail) and `seeded` also gives the made-up world.

The world is built once per test file, not once per test (it took 4 to 9 s each time and was the biggest part of the guards minutes, docs/OPS.md, Actions minutes): `_seeded_world` opens one transaction, seeds inside it and rolls it back when the file is done, the way Django's `setUpTestData` does. Each test runs in a savepoint inside it, so a test that changes the world cannot change what the next test sees. A file with a `transaction=True` test must keep that test in a file of its own, because that kind of test cannot run inside an open transaction."""

import pytest

import config.urls  # noqa: F401  (read once under the test settings, so a test that turns the sandbox on cannot leak its address into the production map)
from apps.sandbox.tests.world import HOST, seeded_world


@pytest.fixture
def sandbox(settings):
    settings.BV_SANDBOX = True
    settings.SANDBOX_HOSTS = [HOST]
    settings.ALLOWED_HOSTS = [HOST, "testserver"]
    settings.ROOT_URLCONF = "apps.sandbox.tests.urlconf"
    settings.MIDDLEWARE = ["apps.sandbox.middleware.SandboxMiddleware", *settings.MIDDLEWARE]
    settings.MAILERS = {"default": {"BACKEND": "apps.sandbox.mail.OutboxBackend"}}
    settings.LAUNCH_GATE_SECONDS = 0


@pytest.fixture(scope="module")
def _seeded_world(django_db_setup, django_db_blocker):
    with seeded_world(django_db_blocker):
        yield


@pytest.fixture
def seeded(_seeded_world, db, sandbox):
    """The made-up world, built once per test file; `sandbox` and `db` still apply per test."""


@pytest.fixture
def web(client):
    """A test client that uses the named sandbox host."""
    client.defaults["HTTP_HOST"] = HOST
    return client
