"""Helpers for the client-address tests: the address Cloud Run connects from, a header as the front end writes it, and the proxy count production really loads."""

import ast
import os
import subprocess
import sys
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROXY = "169.254.1.1"  # REMOTE_ADDR behind Cloud Run: one link-local address for every visitor (measured, docs/OPS.md)


def forwarded(visitor, *sent_by_visitor):
    """X-Forwarded-For as Cloud Run delivers it: whatever the visitor sent first, then the address the front end saw."""
    return ", ".join([*sent_by_visitor, visitor])


def post_as(client, path, data, visitor, *spoofed):
    """A POST that reaches the app through the proxy; `spoofed` entries stand for a header the visitor sent themselves."""
    return client.post(
        path, data, REMOTE_ADDR=PROXY, HTTP_X_FORWARDED_FOR=forwarded(visitor, *spoofed)
    )


@cache
def prod_value(expression):
    """A Python expression on `django.conf.settings` as the production settings module sets it, read in a fresh interpreter (the module edits shared settings)."""
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.prod",
        "DJANGO_SECRET_KEY": "x" * 50,
        "DATABASE_URL": "sqlite:///:memory:",
    }
    code = f"from django.conf import settings; print(repr({expression}))"
    done = subprocess.run(  # noqa: S603  (our own interpreter and a fixed program)
        [sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, check=True
    )
    return ast.literal_eval(done.stdout.strip())


def prod_count():
    """`ALLAUTH_TRUSTED_PROXY_COUNT` as production sets it."""
    return prod_value("settings.ALLAUTH_TRUSTED_PROXY_COUNT")
