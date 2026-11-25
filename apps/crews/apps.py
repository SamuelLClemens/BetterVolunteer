"""App registration for crews (slice SO1): puts a member's crews and held places in "Download my data"."""

from django.apps import AppConfig


class CrewsConfig(AppConfig):
    name = "apps.crews"

    def ready(self):
        from . import export  # noqa: F401, PLC0415  (registers the member's crews in "Download my data")
