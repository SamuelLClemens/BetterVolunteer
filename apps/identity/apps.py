"""App registration for identity (slice ID1): puts a member's check outcomes in "Download my data"."""

from django.apps import AppConfig


class IdentityConfig(AppConfig):
    name = "apps.identity"

    def ready(self):
        from . import export  # noqa: F401, PLC0415  (registers the outcomes in the data export)
