"""Local development settings: debug on, SQLite, local hosts, and the local-only crowd hero."""

from .base import *  # noqa: F403
from .base import BASE_DIR, SECRET_KEY, STATICFILES_DIRS

DEBUG = True
SECRET_KEY = SECRET_KEY or "dev-only-insecure-key"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
MFA_WEBAUTHN_ALLOW_INSECURE_ORIGIN = True  # passkeys work on http://localhost
# Sign-in codes are printed in the server log instead of being emailed.
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}}

# The archived crowd hero is served locally only (gitignored) until it is licensed or recreated (B3).
LOCAL_ASSETS = BASE_DIR / "local-assets"
if LOCAL_ASSETS.exists():
    STATICFILES_DIRS = [*STATICFILES_DIRS, ("local", LOCAL_ASSETS)]
