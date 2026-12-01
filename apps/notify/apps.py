"""App registration for notify: in-app notices, per-kind email choices and the daily email count (slice E4)."""

from importlib import import_module

from django.apps import AppConfig


class NotifyConfig(AppConfig):
    name = "apps.notify"

    def ready(self):
        from . import (  # noqa: F401  (registers the notice kinds; remembers each member's language)
            builtin,
            crewkinds,
            daykinds,
            endorsekinds,
            messagekinds,
            ratingkinds,
            rolekinds,
            signals,
        )

        import_module(
            "apps.notify.findkinds"
        )  # registered after the older kinds, so the choices page lists it after them
        import_module("apps.notify.connectkinds")  # PV1b: connection requests
        import_module("apps.notify.belongingkinds")  # SO2: the recap of a day, in the app only
        import_module(
            "apps.notify.socialkinds"
        )  # SO3: a crew is asked to a social, in the app only
        import_module("apps.notify.statuskinds")  # S2: status reminders
        import_module("apps.profiles.impactkind")  # IM1: the monthly impact email, listed last
        import_module(
            "apps.quests.nextdaykind"
        )  # V2: the "your next day" email after a verified hour
