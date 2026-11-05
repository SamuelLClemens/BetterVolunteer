"""Production settings: secrets from the environment, HTTPS everywhere, hashed and compressed static files."""

import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import ALLOWED_HOSTS, DATABASES, MIDDLEWARE, SECRET_KEY

if not SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY is not set")
if not os.environ.get("DATABASE_URL"):
    # Fail closed: without this the container would fall back to a throwaway SQLite file.
    raise ImproperlyConfigured("DATABASE_URL is not set")

# Neon's pooled connection string runs PgBouncer in transaction mode, which has no server-side cursors.
DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
DEBUG = False
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# The visitor's address. Cloud Run's front end connects from its own link-local address, so REMOTE_ADDR is one value for every visitor
# (measured 2026-11-05, docs/OPS.md "Client address") and every per-address limit, allauth's and the waiting list's
# (apps/waitlist/throttle.py), was one counter for the whole site. The front end is expected to append the visitor's address to
# X-Forwarded-For (not yet seen, so unconfirmed: docs/OPS.md); allauth reads the entry this many places from the end, so entries a
# visitor writes are ignored. Raise it by one for each proxy put in front (a load balancer, Cloudflare's orange cloud on the main
# name). Too high lets a visitor choose their own address; 0 is one counter for everyone again.
ALLAUTH_TRUSTED_PROXY_COUNT = 1
# TEMPORARY (docs/OPS.md "Client address"): logs the shape of X-Forwarded-For, counts and kinds only, so the number above can be
# set from a measurement. The next pull request deletes it (apps/core/xff_diagnostic.py, scripts/xff_counts.py).
MIDDLEWARE = ["apps.core.xff_diagnostic.XffDiagnostic", *MIDDLEWARE]
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^health$"]
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS]
# Passkeys belong to the main address; the temporary run.app address and www cannot use or create them.
WEBAUTHN_RP_ID = os.environ.get("BV_WEBAUTHN_RP_ID", "bettervolunteer.org")
# Links in emails (sign-in links, codes) are always https, whatever the proxy reports.
ACCOUNT_DEFAULT_HTTP_PROTOCOL = "https"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
# Claim documents (slice G1c) go to a private Cloud Storage bucket; without the variable the document step stays off.
# Cloud Run's service account supplies the credentials, so no key is configured. default_acl None keeps uniform access.
if os.environ.get("BV_CLAIM_BUCKET"):
    STORAGES["claim_documents"] = {
        "BACKEND": "storages.backends.gcloud.GoogleCloudStorage",
        "OPTIONS": {"bucket_name": os.environ["BV_CLAIM_BUCKET"], "default_acl": None},
    }
# Profile photos and banners (slices E1, E1b) go to a private Cloud Storage bucket the same way; without the variable every image
# route answers 404 and nothing can be stored. The site never asks for a public or signed address (it streams the bytes itself),
# so the service account needs no signing right and no key is configured.
if os.environ.get("BV_IMAGE_BUCKET"):
    STORAGES["images"] = {
        "BACKEND": "storages.backends.gcloud.GoogleCloudStorage",
        "OPTIONS": {"bucket_name": os.environ["BV_IMAGE_BUCKET"], "default_acl": None},
    }
# Sign-in codes are emailed over SMTP (Resend; slice A2 supplies the host and credentials).
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": os.environ.get("DJANGO_EMAIL_HOST", ""),
            "port": int(os.environ.get("DJANGO_EMAIL_PORT", "587")),
            "username": os.environ.get("DJANGO_EMAIL_USER", ""),
            "password": os.environ.get("DJANGO_EMAIL_PASSWORD", ""),
            "use_tls": True,
        },
    }
}
# HSTS preload is a separate decision after launch, because it is hard to undo.
SILENCED_SYSTEM_CHECKS = ["security.W021"]
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {"bv.xffdiag": {"level": "INFO"}},
}
