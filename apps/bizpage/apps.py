"""App registration for bizpage (slice BZ1): who may fetch the logo and banner a business uploaded."""

from django.apps import AppConfig


class BizpageConfig(AppConfig):
    name = "apps.bizpage"

    def ready(self):
        from apps.media import visibility  # noqa: PLC0415  (models must be loaded first)

        from . import pictures  # noqa: PLC0415

        for (
            kind
        ) in pictures.KINDS:  # a business's logo and banner are public wherever its page shows them
            visibility.register(kind, pictures.can_fetch)
