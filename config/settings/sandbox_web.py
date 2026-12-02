"""Online sandbox settings (slice SB1b): the private test website on Cloud Run. Production's settings (DEBUG off, every secret required, HTTPS, secure cookies) plus the sandbox of sandbox.py, a shared password in front of every path but /health (apps/sandbox/gate.py), the Outbox instead of email, and images in a bucket or off. It refuses to start without its own key, database, hosts and password."""

import os

from django.core.exceptions import ImproperlyConfigured

from . import sandbox_parts
from .prod import *  # noqa: F403
from .prod import INSTALLED_APPS, MIDDLEWARE, SECRET_KEY, STORAGES

BV_SANDBOX = True  # with sandbox.py the only module that sets this; apps/sandbox/guard.py reads it

# The Django key comes only from Secret Manager (prod.py already refuses an empty one): never the development fallback, never a short
# one, because the signed Switch person links (apps/sandbox/signing.py) are only as safe as this key.
if SECRET_KEY == "dev-only-insecure-key" or len(SECRET_KEY) < 50:  # noqa: S105  (the dev fallback, refused)
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY must be the test site's own key of 50 characters or more"
    )

# The shared password (Secret Manager, mapped to this variable by Cloud Run). No password, no site.
SANDBOX_PASSWORD = os.environ.get("BV_SANDBOX_PASSWORD", "")
if len(SANDBOX_PASSWORD) < 20:
    raise ImproperlyConfigured("BV_SANDBOX_PASSWORD must be set to 20 characters or more")

# The test site's own addresses (the run.app host). No default: an empty list would allow nothing and hide the mistake.
SANDBOX_HOSTS = sandbox_parts.hosts("")
if not SANDBOX_HOSTS:
    raise ImproperlyConfigured("BV_SANDBOX_HOSTS must name the test site's host")
ALLOWED_HOSTS = [*SANDBOX_HOSTS]
CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS]
# The first host is the site's own: canonical and emailed links use it, and RunAppRedirect (apps/core/middleware.py) leaves a run.app
# host alone only when it is the main address. Without this every page would be sent on to bettervolunteer.org, production.
SITE_HOST = SANDBOX_HOSTS[0]
WEBAUTHN_RP_ID = SANDBOX_HOSTS[0]

INSTALLED_APPS = [*INSTALLED_APPS, "apps.sandbox"]
MIDDLEWARE = [
    "apps.sandbox.gate.SharedPasswordMiddleware",  # first: nothing, not even a static file, answers before the password
    "apps.sandbox.middleware.SandboxMiddleware",  # banner, noindex header and robots.txt on every page
    *MIDDLEWARE,
]

# No email leaves the test site: prod.py's SMTP mailer is replaced by the Outbox page, and no mail secret is given to the service.
MAILERS = sandbox_parts.OUTBOX
LAUNCH_GATE_SECONDS = 0
INVITE_ONLY = sandbox_parts.ENVIRONMENT["INVITE_ONLY"]
NONPROFIT_OPEN = sandbox_parts.ENVIRONMENT["NONPROFIT_OPEN"]
HOURS_REPORT_OPEN = sandbox_parts.ENVIRONMENT["HOURS_REPORT_OPEN"]

# The image collects its static files under prod.py, which does not install apps.sandbox, so the banner's stylesheet is not in the
# manifest: this storage serves it under its plain name (apps/sandbox/staticstore.py) and WhiteNoise finds it in the app's folder.
# Every other file keeps production's hashed name. Images and claim documents use prod.py's buckets when BV_IMAGE_BUCKET and
# BV_CLAIM_BUCKET are set, and are off otherwise.
STORAGES = {**STORAGES, "staticfiles": {"BACKEND": "apps.sandbox.staticstore.SandboxStaticStorage"}}
WHITENOISE_USE_FINDERS = True
