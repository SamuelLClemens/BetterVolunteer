"""App registration for core: the shell, navigation, languages, health check and security headers."""

from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class CoreConfig(AppConfig):
    name = "apps.core"

    def ready(self):
        # Django ships the empty-choice label without a Hebrew text (and gaps in other languages): our own catalogue
        # carries it, so a select that offers no choice yet reads in the page's language.
        from django.db.models import fields

        fields.BLANK_CHOICE_LABEL = _("- Select an option -")
