"""Local development settings: debug on, SQLite, local hosts, and the local-only crowd hero."""

from .base import *  # noqa: F403
from .base import BASE_DIR, SECRET_KEY, STATICFILES_DIRS

DEBUG = True
SECRET_KEY = SECRET_KEY or "dev-only-insecure-key"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]

# The archived crowd hero is served locally only (gitignored) until it is licensed or recreated (B3).
LOCAL_ASSETS = BASE_DIR / "local-assets"
if LOCAL_ASSETS.exists():
    STATICFILES_DIRS = [*STATICFILES_DIRS, ("local", LOCAL_ASSETS)]
