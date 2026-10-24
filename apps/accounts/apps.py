"""App registration for accounts: the custom user (identified by email) and the sign-in receivers."""

from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "apps.accounts"

    def ready(self):
        from . import signals  # noqa: F401  (registers the sign-in receivers)
