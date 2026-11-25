"""App registration for company (slice BZ2): puts a member's place on a company team in "Download my data"."""

from django.apps import AppConfig


class CompanyConfig(AppConfig):
    name = "apps.company"

    def ready(self):
        from . import export  # noqa: F401, PLC0415  (registers the member's team place in "Download my data")
