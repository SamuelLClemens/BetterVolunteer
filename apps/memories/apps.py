"""App registration for the journal (slice JR1): the rule that lets a shared entry's photo be fetched, and the member's entries in "Download my data". Every part is OFF: data/memories.json."""

from django.apps import AppConfig


class MemoriesConfig(AppConfig):
    name = "apps.memories"

    def ready(self):
        from apps.media import services as media  # noqa: PLC0415  (models must be loaded first)
        from apps.media import visibility  # noqa: PLC0415

        from . import export, rules  # noqa: F401, PLC0415  (the export part registers itself)

        visibility.register(media.JOURNAL, rules.may_fetch_photo)
