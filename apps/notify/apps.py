"""App registration for notify: in-app notices, per-kind email choices and the daily email count (slice E4)."""

from importlib import import_module

from django.apps import AppConfig


class NotifyConfig(AppConfig):
    name = "apps.notify"

    def ready(self):
        from . import builtin, daykinds, endorsekinds, messagekinds, rolekinds, signals  # noqa: F401  (registers the notice kinds; remembers each member's language)

        import_module(
            "apps.notify.findkinds"
        )  # registered after the older kinds, so the choices page lists it after them
        import_module("apps.notify.connectkinds")  # PV1b: connection requests, listed last
