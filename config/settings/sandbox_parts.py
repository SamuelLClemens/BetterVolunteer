"""What the local sandbox (sandbox.py) and the online test website (sandbox_web.py) share: the sandbox hosts read from BV_SANDBOX_HOSTS, the Outbox mailer and the environment switches forced by data/sandbox/overrides.json. It sets no setting itself."""

import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def hosts(default):
    """The host names in BV_SANDBOX_HOSTS (comma-separated, lower case), or `default` when it is unset."""
    raw = os.environ.get("BV_SANDBOX_HOSTS", default)
    return [h.strip().lower() for h in raw.split(",") if h.strip()]


# No email leaves the sandbox: every message is kept in the Outbox page (apps/sandbox/mail.py).
OUTBOX = {"default": {"BACKEND": "apps.sandbox.mail.OutboxBackend"}}

# The environment switches are forced by the same file as the JSON switches.
ENVIRONMENT = json.loads((BASE_DIR / "data" / "sandbox" / "overrides.json").read_text("utf-8"))[
    "environment"
]
