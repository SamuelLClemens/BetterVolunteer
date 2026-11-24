"""Fixtures for the sandbox tests: `sandbox` turns the sandbox on for one test (setting, host, address map, middleware, Outbox mail) and `seeded` also builds the made-up world."""

import pytest
from django.core.management import call_command

import config.urls  # noqa: F401  (read once under the test settings, so a test that turns the sandbox on cannot leak its address into the production map)

HOST = "sandbox.test"


@pytest.fixture
def sandbox(settings):
    settings.BV_SANDBOX = True
    settings.SANDBOX_HOSTS = [HOST]
    settings.ALLOWED_HOSTS = [HOST, "testserver"]
    settings.ROOT_URLCONF = "apps.sandbox.tests.urlconf"
    settings.MIDDLEWARE = ["apps.sandbox.middleware.SandboxMiddleware", *settings.MIDDLEWARE]
    settings.MAILERS = {"default": {"BACKEND": "apps.sandbox.mail.OutboxBackend"}}
    settings.LAUNCH_GATE_SECONDS = 0


@pytest.fixture
def seeded(db, sandbox):
    call_command("seed_sandbox", verbosity=0)


@pytest.fixture
def web(client):
    """A test client that uses the named sandbox host."""
    client.defaults["HTTP_HOST"] = HOST
    return client
