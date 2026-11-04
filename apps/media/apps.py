"""App registration for media: files go with their rows, and the data export lists each image's metadata (slice E1)."""

from django.apps import AppConfig


class MediaConfig(AppConfig):
    name = "apps.media"

    def ready(self):
        from . import export, signals  # noqa: F401  (register the exporter and the file clean-up)
