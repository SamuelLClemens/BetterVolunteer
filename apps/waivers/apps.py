"""App registration for waivers (slice C14): puts a member's accepted waivers in "Download my data"."""

from django.apps import AppConfig


class WaiversConfig(AppConfig):
    name = "apps.waivers"

    def ready(self):
        from . import export  # noqa: F401, PLC0415  (registers the member's acceptances in the data export)
