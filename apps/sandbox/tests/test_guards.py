"""The two guards: under the production settings no sandbox address resolves and the seed command refuses; under the sandbox settings a wrong host gets 404; and nothing but the sandbox settings file sets the sandbox setting."""

import pathlib

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import Resolver404, resolve

ROOT = pathlib.Path(__file__).resolve().parents[3]


def test_no_sandbox_address_resolves_under_the_production_map():
    for path in ("/sandbox/", "/sandbox/outbox/", "/sandbox/clock/", "/sandbox/reset/"):
        with pytest.raises(Resolver404):
            resolve(path)


def test_the_seed_command_refuses_without_the_sandbox_setting(db):
    with pytest.raises(CommandError, match="not the sandbox"):
        call_command("seed_sandbox")


def test_the_seed_command_refuses_when_another_host_may_reach_the_site(db, sandbox, settings):
    settings.ALLOWED_HOSTS = ["sandbox.test", "bettervolunteer.org"]
    with pytest.raises(CommandError, match="SANDBOX_HOSTS"):
        call_command("seed_sandbox")


def test_the_seed_and_reset_refuse_a_database_with_a_real_person(db, sandbox):
    # A wrong database address in the test site's secret must never flush real people (SB1b).
    from django.contrib.auth import get_user_model

    from apps.sandbox import seeding

    get_user_model().objects.create_user(email="someone@real-domain.test")
    with pytest.raises(CommandError, match="example.com"):
        call_command("seed_sandbox")
    with pytest.raises(CommandError, match="example.com"):
        seeding.reset()
    assert get_user_model().objects.filter(email="someone@real-domain.test").exists()


def test_a_wrong_host_gets_404_on_every_tool(sandbox, client, settings):
    settings.ALLOWED_HOSTS = [
        "sandbox.test",
        "other.test",
    ]  # the host is allowed by Django, but not named
    client.defaults["HTTP_HOST"] = "other.test"
    for path in ("/sandbox/", "/sandbox/outbox/", "/sandbox/clock/", "/sandbox/reset/"):
        assert client.get(path).status_code == 404
    assert client.post("/sandbox/in/", {"person": "new"}).status_code == 404


def test_the_setting_off_gets_404_even_for_a_named_host(sandbox, web, settings):
    settings.BV_SANDBOX = False
    assert web.get("/sandbox/").status_code == 404


def test_only_the_sandbox_settings_file_turns_the_setting_on():
    hits = []
    for folder in ("config", "apps"):
        for file in (ROOT / folder).rglob("*.py"):
            text = file.read_text(encoding="utf-8")
            if "BV_SANDBOX = True" in text and "tests" not in file.parts:
                hits.append(file.relative_to(ROOT).as_posix())
    assert sorted(hits) == ["config/settings/sandbox.py", "config/settings/sandbox_web.py"]


def test_the_sandbox_settings_keep_mail_in_the_outbox_and_the_world_closed():
    import config.settings.sandbox as sb

    assert sb.BV_SANDBOX is True
    assert sb.MAILERS["default"]["BACKEND"] == "apps.sandbox.mail.OutboxBackend"
    assert set(sb.ALLOWED_HOSTS) == set(sb.SANDBOX_HOSTS)
    assert sb.BV_COUNTRY == ""  # both countries live in one sandbox
