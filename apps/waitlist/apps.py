"""App registration for the waiting list: the account hooks (joined marking and the data export) are registered when the app loads (slice L1)."""

from django.apps import AppConfig


class WaitlistConfig(AppConfig):
    name = "apps.waitlist"

    def ready(self):
        from . import hooks  # noqa: F401  (registers the joined marking and the exporter)
