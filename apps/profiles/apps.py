"""App registration for profiles: the member's contributions profile, its thermometer and badges, its photo and banner, and who may see it (slices C10, E1b)."""

from django.apps import AppConfig


class ProfilesConfig(AppConfig):
    name = "apps.profiles"

    def ready(self):
        from apps.media import visibility  # noqa: PLC0415  (models must be loaded first)

        from . import impactexport, look, pictures  # noqa: PLC0415, F401  (the export parts register themselves, look its blocks; the digest's notice kind is registered by apps.notify, so it is listed last)

        # A public profile's photo and banner may be fetched by anyone it shows them to (E1b).
        for kind in pictures.KINDS:
            visibility.register(kind, pictures.can_fetch)
