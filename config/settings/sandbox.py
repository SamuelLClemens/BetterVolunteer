"""Sandbox settings (slice SB1): the made-up world for the owner's tests. The only module that sets BV_SANDBOX true, so production, which never imports it, can never serve a sandbox page; its own database file, its mail goes to the Outbox page and nothing leaves, and every held switch is forced ON by data/sandbox/overrides.json."""

import json
import os

import dj_database_url

from .dev import *  # noqa: F403
from .dev import BASE_DIR, INSTALLED_APPS, MIDDLEWARE

BV_SANDBOX = True  # nothing else in the project sets this; apps/sandbox/guard.py reads it
# The hosts that may reach a sandbox tool. A tool also answers 404 for any other host name (second, independent guard).
SANDBOX_HOSTS = [
    h.strip().lower()
    for h in os.environ.get("BV_SANDBOX_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]
ALLOWED_HOSTS = [*SANDBOX_HOSTS]
INSTALLED_APPS = [*INSTALLED_APPS, "apps.sandbox"]
MIDDLEWARE = [
    "apps.sandbox.middleware.SandboxMiddleware",  # banner, noindex header and robots.txt on every page
    *MIDDLEWARE,
]
# Its own database (a file next to the project) so a local sandbox never touches db.sqlite3.
DATABASES = {"default": dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'sandbox.sqlite3'}")}
# No email leaves the sandbox: every message is kept in the Outbox page (apps/sandbox/mail.py).
MAILERS = {"default": {"BACKEND": "apps.sandbox.mail.OutboxBackend"}}
LAUNCH_GATE_SECONDS = 0

# The environment switches are forced by the same file as the JSON switches.
_OVERRIDES = json.loads((BASE_DIR / "data" / "sandbox" / "overrides.json").read_text("utf-8"))
INVITE_ONLY = _OVERRIDES["environment"]["INVITE_ONLY"]
NONPROFIT_OPEN = _OVERRIDES["environment"]["NONPROFIT_OPEN"]
HOURS_REPORT_OPEN = _OVERRIDES["environment"]["HOURS_REPORT_OPEN"]
