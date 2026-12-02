"""The online test website's settings (config/settings/sandbox_web.py, SB1b): each is read in a fresh Python, as Cloud Run would, because a refusal happens at import. Debug off, the Outbox and not email, the password gate first, its own hosts and never production's address; it refuses to start without its key (never the development one), database, hosts or password. The banner's stylesheet, missing from the image's manifest, is named plainly instead of failing every page."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from whitenoise.storage import CompressedManifestStaticFilesStorage

from apps.sandbox.staticstore import SandboxStaticStorage

ROOT = Path(__file__).resolve().parents[3]
HOST = "bv-sandbox-probe.a.run.app"
GOOD = {
    "DJANGO_SECRET_KEY": "k" * 60,  # made up for the test
    "DATABASE_URL": "sqlite:////tmp/bv-sandbox-probe.sqlite3",
    "BV_SANDBOX_HOSTS": f"{HOST.upper()}, ",
    "BV_SANDBOX_PASSWORD": "probe-" + "p" * 24,
}
READ = """
import json
import django
from django.conf import settings
django.setup()
print(json.dumps({
    "debug": settings.DEBUG, "mail": settings.MAILERS["default"]["BACKEND"], "sandbox": settings.BV_SANDBOX,
    "hosts": settings.ALLOWED_HOSTS, "sandbox_hosts": settings.SANDBOX_HOSTS, "site": settings.SITE_HOST,
    "rp": settings.WEBAUTHN_RP_ID, "csrf": settings.CSRF_TRUSTED_ORIGINS, "first": settings.MIDDLEWARE[:3],
    "apps": "apps.sandbox" in settings.INSTALLED_APPS, "ssl": settings.SECURE_SSL_REDIRECT,
    "cookie": settings.SESSION_COOKIE_SECURE, "static": settings.STORAGES["staticfiles"]["BACKEND"],
    "images": "images" in settings.STORAGES, "finders": settings.WHITENOISE_USE_FINDERS,
}))
"""


def run(env_changes, code=READ):
    env = {
        k: v for k, v in os.environ.items() if not k.startswith(("DJANGO_", "BV_", "DATABASE_URL"))
    }
    env.update({"DJANGO_SETTINGS_MODULE": "config.settings.sandbox_web", **env_changes})
    return subprocess.run(  # noqa: S603  (this Python on a fixed snippet)
        [sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120
    )


def test_the_online_settings_are_production_safe_and_point_only_at_the_test_site():
    result = run(GOOD)
    assert result.returncode == 0, result.stderr[-2000:]
    s = json.loads(result.stdout.strip().splitlines()[-1])
    assert s["debug"] is False
    assert s["sandbox"] is True and s["apps"] is True
    assert s["mail"] == "apps.sandbox.mail.OutboxBackend", "no email may leave the test site"
    assert s["hosts"] == s["sandbox_hosts"] == [HOST]
    assert s["site"] == s["rp"] == HOST, "otherwise RunAppRedirect sends every page to production"
    assert s["csrf"] == [f"https://{HOST}"]
    assert s["first"] == [
        "apps.sandbox.gate.SharedPasswordMiddleware",
        "apps.sandbox.middleware.SandboxMiddleware",
        "apps.core.middleware.RunAppRedirect",
    ]
    assert s["ssl"] is True and s["cookie"] is True
    assert s["static"] == "apps.sandbox.staticstore.SandboxStaticStorage"
    assert s["finders"] is True
    assert s["images"] is False, "images stay off until BV_IMAGE_BUCKET names a bucket"


def test_an_image_bucket_turns_images_on():
    result = run({**GOOD, "BV_IMAGE_BUCKET": "bv-sandbox-probe-images"})
    assert result.returncode == 0, result.stderr[-2000:]
    assert json.loads(result.stdout.strip().splitlines()[-1])["images"] is True


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"BV_SANDBOX_PASSWORD": ""}, "BV_SANDBOX_PASSWORD"),
        ({"BV_SANDBOX_PASSWORD": "short-password"}, "BV_SANDBOX_PASSWORD"),
        ({"DJANGO_SECRET_KEY": ""}, "DJANGO_SECRET_KEY"),
        ({"DJANGO_SECRET_KEY": "dev-only-insecure-key"}, "DJANGO_SECRET_KEY"),
        ({"DJANGO_SECRET_KEY": "k" * 49}, "DJANGO_SECRET_KEY"),
        ({"DATABASE_URL": ""}, "DATABASE_URL"),
        ({"BV_SANDBOX_HOSTS": ""}, "BV_SANDBOX_HOSTS"),
        ({"BV_SANDBOX_HOSTS": " , "}, "BV_SANDBOX_HOSTS"),
    ],
)
def test_it_refuses_to_start_without_each_secret(change, message):
    env = {**GOOD, **change}
    env = {k: v for k, v in env.items() if v != ""}
    result = run(env, code="import config.settings.sandbox_web")
    assert result.returncode != 0
    assert "ImproperlyConfigured" in result.stderr and message in result.stderr


@pytest.fixture
def manifest_root(tmp_path):
    """A static folder as the image builds it under prod.py: core files hashed, no sandbox entry."""
    (tmp_path / "css").mkdir()
    (tmp_path / "css" / "tokens.1a2b3c.css").write_text("x")
    (tmp_path / "staticfiles.json").write_text(
        json.dumps(
            {"paths": {"css/tokens.css": "css/tokens.1a2b3c.css"}, "version": "1.1", "hash": "h"}
        )
    )
    return tmp_path


def test_production_storage_fails_on_the_banner_stylesheet(manifest_root):
    # The reason for SandboxStaticStorage: with debug off every page that carries the banner would be a 500.
    with pytest.raises(ValueError, match="sandbox/banner.css"):
        CompressedManifestStaticFilesStorage(location=manifest_root).stored_name(
            "sandbox/banner.css"
        )


def test_the_sandbox_storage_names_the_banner_plainly_and_keeps_every_other_rule(manifest_root):
    storage = SandboxStaticStorage(location=manifest_root)
    assert storage.stored_name("sandbox/banner.css") == "sandbox/banner.css"
    assert storage.stored_name("css/tokens.css") == "css/tokens.1a2b3c.css"
    with pytest.raises(ValueError):
        storage.stored_name(
            "css/missing.css"
        )  # outside sandbox/ a missing file still fails, as in production
