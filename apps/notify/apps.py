"""App registration for notify: in-app notices, per-kind email choices and the daily email count (slice E4)."""

from django.apps import AppConfig


class NotifyConfig(AppConfig):
    name = "apps.notify"

    def ready(self):
        from . import builtin, daykinds, endorsekinds, rolekinds, signals  # noqa: F401  (registers the notice kinds; remembers each member's language)
