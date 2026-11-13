"""App registration for the data split tooling (no models, no migrations: it only reads and writes other apps' tables when the owner runs a command)."""

from django.apps import AppConfig


class CountrySplitConfig(AppConfig):
    name = "apps.countrysplit"
    default_auto_field = "django.db.models.BigAutoField"
