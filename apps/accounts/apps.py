"""App registration for accounts: the custom user (identified by email) and the sign-in receivers."""

from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "apps.accounts"

    def ready(self):
        from . import mailguard, signals  # noqa: F401  (registers the sign-in receivers)

        mailguard.install()  # P2: no mail to an assisted member's `.invalid` address, from any sender
