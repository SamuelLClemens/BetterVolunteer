"""The made-up world for a whole test file: one transaction that seeds once and rolls back at the end (used by conftest.py; a test file that needs the seed built under other settings wraps it, as test_seed_bz9.py does)."""

from contextlib import ExitStack, contextmanager

from django.core.management import call_command
from django.db import transaction
from django.test import override_settings

HOST = "sandbox.test"


@contextmanager
def seeded_world(django_db_blocker):
    with ExitStack() as stack:
        stack.enter_context(
            override_settings(
                BV_SANDBOX=True, SANDBOX_HOSTS=[HOST], ALLOWED_HOSTS=[HOST, "testserver"]
            )
        )
        stack.enter_context(django_db_blocker.unblock())
        stack.enter_context(transaction.atomic())
        call_command("seed_sandbox", verbosity=0)
        yield
        transaction.set_rollback(True)
