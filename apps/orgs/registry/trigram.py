"""Trigram index on register names (L7, PostgreSQL only): time the name search, build the index, time it again and keep the index only if it pays. `manage.py index_registry_names` runs it; no migration builds the index, because the founder asked for the before and after numbers first."""

import statistics
import time

from django.db import connection

from ..models import RegistryEntry
from . import listing, size

INDEXES = (
    ("registry_name_trgm", "name"),
    ("registry_name_alt_trgm", "name_alt"),
)  # on UPPER(column::text), the form Django's icontains compiles to, so the search uses them as it is; the other-language name needs one too, or the OR of the two columns scans the table
WORDS = (
    "church",
    "food bank",
    "habitat",
    "smith",
    "first baptist",
)  # common and rare words and a two-word search
KEEP_RATIO = 0.5  # the index stays only if the median search takes at most this share of the time it took without it
ROOM_MB = 150  # what a trigram index on about 1.4 million names may add (not measured on the real data: the command measures the size and reports it)
TABLE = RegistryEntry._meta.db_table


def exists():
    """True when both trigram indexes are there."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT count(*) FROM pg_indexes WHERE tablename = %s AND indexname = ANY(%s)",
            [TABLE, [name for name, _ in INDEXES]],
        )
        return cursor.fetchone()[0] == len(INDEXES)


def create():
    """Make the extension and both indexes without locking the table (`CONCURRENTLY` needs autocommit, as a management command has), then refresh the planner's statistics."""
    with connection.cursor() as cursor:
        cursor.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        for name, column in INDEXES:
            cursor.execute(
                f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {TABLE} "
                f"USING gin (UPPER({column}::text) gin_trgm_ops)"
            )
        cursor.execute(f"ANALYZE {TABLE}")


def drop():
    """Remove both indexes (the extension stays)."""
    with connection.cursor() as cursor:
        for name, _ in INDEXES:
            cursor.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")


def index_bytes():
    """The size of both indexes in bytes (0 when they are not there)."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT coalesce(sum(pg_relation_size(indexrelid)), 0) FROM pg_stat_user_indexes "
            "WHERE relname = %s AND indexrelname = ANY(%s)",
            [TABLE, [name for name, _ in INDEXES]],
        )
        return int(cursor.fetchone()[0])


def measure(country, words, runs):
    """{word: median seconds} of the real name search (`listing.search`, the page's own code) over `runs` timed runs after one that warms the cache."""
    found = {}
    for word in words:
        times = []
        for run in range(runs + 1):  # the first run only warms the cache
            started = time.perf_counter()
            try:
                listing.search(country, word)
                took = time.perf_counter() - started
            except (
                listing.Slow
            ):  # the page's own time budget ran out: count the budget, not a crash
                took = listing.BUDGET_MS / 1000
            if run:
                times.append(took)
        found[word] = statistics.median(times)
    return found


def verdict(before, after, database_mb):
    """(keep, why): keep the index when the median over the words is at most KEEP_RATIO of what it was and the database is under the limit."""
    slow, quick = statistics.median(before.values()), statistics.median(after.values())
    if database_mb > size.STOP_MB:
        return False, f"the database is {database_mb} MB, over the {size.STOP_MB} MB limit"
    if quick > KEEP_RATIO * slow:
        return (
            False,
            f"the median search went from {slow * 1000:.0f} ms to {quick * 1000:.0f} ms, not under {KEEP_RATIO:.0%} of it",
        )
    return True, f"the median search went from {slow * 1000:.0f} ms to {quick * 1000:.0f} ms"
