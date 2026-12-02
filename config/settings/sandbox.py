"""Sandbox settings (slice SB1): the made-up world for the owner's tests on this computer. With sandbox_web.py (the online copy) the only modules that set BV_SANDBOX true, so production, which imports neither, can never serve a sandbox page; its own database file, its mail goes to the Outbox page and nothing leaves, and every held switch is forced ON by data/sandbox/overrides.json."""

import dj_database_url

from . import sandbox_parts
from .dev import *  # noqa: F403
from .dev import BASE_DIR, INSTALLED_APPS, MIDDLEWARE

BV_SANDBOX = True  # nothing else but sandbox_web.py sets this; apps/sandbox/guard.py reads it
# The hosts that may reach a sandbox tool. A tool also answers 404 for any other host name (second, independent guard).
SANDBOX_HOSTS = sandbox_parts.hosts("localhost,127.0.0.1")
ALLOWED_HOSTS = [*SANDBOX_HOSTS]
INSTALLED_APPS = [*INSTALLED_APPS, "apps.sandbox"]
MIDDLEWARE = [
    "apps.sandbox.middleware.SandboxMiddleware",  # banner, noindex header and robots.txt on every page
    *MIDDLEWARE,
]
# Its own database (a file next to the project) so a local sandbox never touches db.sqlite3.
DATABASES = {"default": dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'sandbox.sqlite3'}")}
MAILERS = sandbox_parts.OUTBOX
LAUNCH_GATE_SECONDS = 0

INVITE_ONLY = sandbox_parts.ENVIRONMENT["INVITE_ONLY"]
NONPROFIT_OPEN = sandbox_parts.ENVIRONMENT["NONPROFIT_OPEN"]
HOURS_REPORT_OPEN = sandbox_parts.ENVIRONMENT["HOURS_REPORT_OPEN"]
