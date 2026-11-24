"""App registration for audience: who sees what, connections and their named lists (slice PV1)."""

from django.apps import AppConfig


class AudienceConfig(AppConfig):
    name = "apps.audience"

    def ready(self):
        from . import connections, signals  # noqa: F401  (the export and the block receiver)
