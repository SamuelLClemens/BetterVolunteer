"""Synthetic data for the SU1 tests (metros, shortlist, report, invitations): made-up register entries, enriched pages and supply settings; every address is at example.com."""

from dataclasses import replace

from django.utils import timezone

from apps.orgs import supply
from apps.orgs.models import Enrichment, RegistryEntry, RegistryKind, RegistryStatus

PC, CHURCH = RegistryKind.PUBLIC_CHARITY, RegistryKind.CHURCH


def entry(country, number, name, city, kind=PC, status=RegistryStatus.ACTIVE, name_alt=""):
    return RegistryEntry(
        country=country, identifier=number, name=name, name_alt=name_alt, city=city,
        status=status, kind=kind, loaded_at="2026-10-01",
    )  # fmt: skip


def entries(*rows):
    """Save register entries given as (country, number, name, city[, kind[, status]])."""
    RegistryEntry.objects.bulk_create([entry(*row) for row in rows])


def page(country, number, mission="", email="", programs=(), revenue=None, **fields):
    return Enrichment.objects.create(
        country=country, identifier=number, fetched_at=timezone.now(), mission=mission,
        email=email, programs=list(programs), revenue=revenue, **fields,
    )  # fmt: skip


def settings_with(monkeypatch, **changes):
    """The supply settings with some values changed, whatever data/supply.json says."""
    real = supply.settings()
    monkeypatch.setattr(supply, "settings", lambda: replace(real, **changes))
