"""Trigram index tests (L7): the keep-or-drop rule, the command on SQLite, and, on the CI PostgreSQL, that the index is made, is the one the name search uses, and goes again."""

import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from django.db.models import Q

from apps.orgs.models import RegistryEntry, RegistryKind, RegistryStatus
from apps.orgs.registry import size, trigram

from .conftest import _entry

POSTGRESQL = pytest.mark.skipif(
    connection.vendor != "postgresql", reason="trigram indexes exist only on PostgreSQL"
)


ROWS = 300_000  # made-up names; enough for the CI runner to show a difference, small enough to build in seconds
FIRST = (
    "GRACE",
    "HOPE",
    "UNITY",
    "RIVERSIDE",
    "LAKESIDE",
    "HERITAGE",
    "NEW LIFE",
    "TRINITY",
    "BETHEL",
    "SUNRISE",
)
LAST = (
    "CHURCH",
    "FOUNDATION",
    "FOOD BANK",
    "ASSOCIATION",
    "FUND",
    "MINISTRIES",
    "CENTER",
    "CLUB",
    "SOCIETY",
    "LEAGUE",
)
WORDS = ("church", "food bank", "riverside", "zzzq")


def timings(seconds):
    return dict.fromkeys(("church", "smith", "habitat"), seconds)


def test_the_index_is_kept_when_the_search_is_at_least_twice_as_fast():
    keep, why = trigram.verdict(timings(1.0), timings(0.1), database_mb=300)
    assert keep and "1000 ms to 100 ms" in why


def test_the_index_goes_again_when_it_does_not_pay():
    keep, why = trigram.verdict(timings(1.0), timings(0.7), database_mb=300)
    assert not keep and "not under 50%" in why


def test_the_index_goes_again_when_the_database_would_pass_the_limit():
    keep, why = trigram.verdict(timings(1.0), timings(0.1), database_mb=size.STOP_MB + 1)
    assert not keep and "limit" in why


def test_the_command_does_nothing_off_postgresql():
    if connection.vendor == "postgresql":
        pytest.skip("this is the SQLite path")
    for options in ({}, {"measure_only": True}, {"drop": True}):
        with pytest.raises(CommandError, match="Only PostgreSQL"):
            call_command("index_registry_names", **options)


@POSTGRESQL
@pytest.mark.django_db(transaction=True)
def test_the_indexes_are_made_used_by_the_name_search_and_removed():
    RegistryEntry.objects.bulk_create(
        [
            _entry("US", f"99{n:07d}", f"Example Food Bank {n}", "Austin, TX", RegistryStatus.ACTIVE, RegistryKind.PUBLIC_CHARITY)
            for n in range(1, 30)
        ]
    )  # fmt: skip
    try:
        trigram.create()
        trigram.create()  # safe to run again
        assert trigram.exists() and trigram.index_bytes() > 0
        search = RegistryEntry.objects.filter(
            Q(name__icontains="food") | Q(name_alt__icontains="food")
        )
        with connection.cursor() as cursor:
            cursor.execute("SET enable_seqscan = off")  # a 29-row table is always scanned otherwise
        try:
            plan = search.explain()
        finally:
            with connection.cursor() as cursor:
                cursor.execute("RESET enable_seqscan")
        assert "registry_name_trgm" in plan and "registry_name_alt_trgm" in plan
    finally:
        trigram.drop()
    assert not trigram.exists() and trigram.index_bytes() == 0


@POSTGRESQL
@pytest.mark.django_db(transaction=True)
def test_the_name_search_is_timed_without_and_with_the_index_on_a_larger_table(request):
    """The before and after numbers of slice L7 on the CI database (synthetic rows, a shared runner: read the trend, not the milliseconds). Only the plan is asserted; the timing goes to the log."""
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO orgs_registryentry (country, identifier, status, kind, loaded_at, name, name_alt, city) "
            "SELECT 'US', lpad(g::text, 9, '0'), 1, 1, DATE '2026-11-01', "
            "(%s::text[])[1 + g %% 10] || ' ' || (%s::text[])[1 + (g / 10) %% 10] || ' ' || g, '', "
            "'TOWN' || (g %% 5000) || ', TX' FROM generate_series(1, %s) g",
            [list(FIRST), list(LAST), ROWS],
        )
        cursor.execute("ANALYZE orgs_registryentry")
    report = request.config.pluginmanager.getplugin("terminalreporter")
    try:
        before = trigram.measure("US", WORDS, runs=3)
        trigram.create()
        after = trigram.measure("US", WORDS, runs=3)
        line = ", ".join(f"{w}: {before[w] * 1000:.0f} to {after[w] * 1000:.0f} ms" for w in WORDS)
        report.write_line(
            f"\nL7 name search on {ROWS} synthetic rows, without then with the trigram index (median of 3): {line}; indexes {trigram.index_bytes() / size.MB:.1f} MB"
        )
    finally:
        trigram.drop()
