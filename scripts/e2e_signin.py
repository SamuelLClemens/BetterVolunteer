"""Sandbox end to end for sign-in by emailed code and the rate limits (BVA-10): runs in a throwaway test database with the test mail backend, prints each measured count, and refuses any production host or database. Usage: uv run python scripts/e2e_signin.py"""

import os
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
PRODUCTION = ("bettervolunteer.org", "bettervolunteer.com", "run.app", "neon.tech", "cloudsql")
LOCAL = ("", "localhost", "127.0.0.1", "::1")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")


def refuse_production():
    """Exit unless the settings are the test or sandbox ones and the database is a local file or a local server."""
    module = os.environ["DJANGO_SETTINGS_MODULE"]
    if module not in ("config.settings.test", "config.settings.sandbox"):
        sys.exit(f"Refused: settings module {module} is not the test or sandbox one.")
    url = os.environ.get("DATABASE_URL", "")
    host = (urlparse(url).hostname or "").lower()
    if any(mark in url.lower() for mark in PRODUCTION) or host not in LOCAL:
        sys.exit("Refused: DATABASE_URL does not point to a local database.")
    for name, value in os.environ.items():
        if name.startswith(("BV_BASE", "SMOKE", "E2E")) and any(m in value for m in PRODUCTION):
            sys.exit(f"Refused: {name} names a production host.")


def main():
    refuse_production()
    import django

    django.setup()
    from django.db import connection
    from django.test import Client
    from django.test.runner import DiscoverRunner
    from django.test.utils import setup_test_environment

    setup_test_environment()  # swaps the mail backend for the in-memory outbox: no mail leaves the machine
    runner = DiscoverRunner(verbosity=0, interactive=False)
    old = runner.setup_databases()
    try:
        from apps.accounts.tests import e2e_flow as flow

        client = Client()
        flow.seed_member()
        flow.reset()
        done = flow.sign_in(client)
        print(f"engine: {connection.vendor}")
        print(f"sign in with the emailed code: {done.status_code} to {done['Location']}")
        print(f"session proof (page opens, status after log out): {flow.session_proof(client)}")
        answers, sent = flow.code_per_address(client)
        print(f"code, one address: {answers}, emails sent {sent}")
        visitor = flow.code_per_visitor(client)
        print(f"code, one visitor: tries 20 and 21 -> {visitor[19]}, {visitor[20]}")
        wrong, still = flow.wrong_codes(client)
        print(f"wrong guesses: {[a[0] for a in wrong[:4]]}, right code afterwards works: {still}")
        print(f"passkey start, 40 tries: {sorted(set(flow.passkey_start(client)))}")
        from apps.waitlist import config
        from apps.waitlist.tests.conftest import sign_up

        flow.reset()
        tries = config.settings().client_tries
        codes = [sign_up(client, f"e2e.w{n}@example.test").status_code for n in range(tries + 1)]
        print(f"waiting list, one browser: {tries} tries -> {set(codes[:-1])}, next -> {codes[-1]}")
    finally:
        runner.teardown_databases(old)


if __name__ == "__main__":
    main()
