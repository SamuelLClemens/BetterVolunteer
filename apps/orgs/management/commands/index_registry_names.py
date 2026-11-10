"""Management command: time the register name search, build the trigram index on register names, time it again and keep the index only if it pays (L7, PostgreSQL only)."""

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection

from apps.orgs.registry import size, trigram

MB = size.MB


class Command(BaseCommand):
    help = (
        "Measure the name search (US by default), build a trigram index on register names, measure again and keep the index "
        "only when the median search takes at most half as long and the database stays under 700 MB. Prints both numbers, "
        "for the pull request or the owner. PostgreSQL only. Run it on the live database with scripts/load-registry.sh's job recipe (docs/OPS.md)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--country", default="US", help="the register to search (default US)")
        parser.add_argument("--runs", type=int, default=5, help="timed runs per word (default 5)")
        parser.add_argument(
            "--word", action="append", help="a word to search for (repeat; default: a fixed set)"
        )
        parser.add_argument(
            "--measure-only", action="store_true", help="time the search and stop; build nothing"
        )
        parser.add_argument(
            "--drop", action="store_true", help="remove the trigram indexes and stop"
        )

    def handle(self, *args, country, runs, word, measure_only, drop, **options):
        if connection.vendor != "postgresql":
            raise CommandError(
                "Only PostgreSQL has trigram indexes: nothing to do on this database."
            )
        if drop:
            trigram.drop()
            self.stdout.write("The trigram indexes are removed.")
            return
        if trigram.exists():
            raise CommandError(
                "The trigram indexes exist already. Run with --drop first to measure the search without them."
            )
        words = tuple(word or trigram.WORDS)
        self.stdout.write(f"Size before: {size.describe(size.read())}.")
        before = trigram.measure(country.upper(), words, runs)
        self._show("Without the index", before)
        if measure_only:
            return
        database_mb = size.read_bytes()[0] / MB
        if database_mb + trigram.ROOM_MB > size.STOP_MB:
            raise CommandError(
                f"The database is {database_mb:.0f} MB and the index may add about {trigram.ROOM_MB} MB: "
                f"past the {size.STOP_MB} MB limit. Nothing was built."
            )
        try:
            trigram.create()
        except (
            DatabaseError
        ) as error:  # no pg_trgm on this server, or no right to make the extension or the index
            trigram.drop()
            raise CommandError(
                f"The trigram index could not be built ({error}). Nothing is kept."
            ) from error
        after = trigram.measure(country.upper(), words, runs)
        self._show("With the index", after)
        database_mb = round(size.read_bytes()[0] / MB, 1)
        self.stdout.write(
            f"The indexes take {trigram.index_bytes() / MB:.1f} MB; the database is {database_mb} MB."
        )
        keep, why = trigram.verdict(before, after, database_mb)
        if keep:
            self.stdout.write(self.style.SUCCESS(f"Kept: {why}."))
        else:
            trigram.drop()
            self.stdout.write(self.style.WARNING(f"Removed again: {why}."))

    def _show(self, title, found):
        self.stdout.write(f"{title} (median of the timed runs):")
        for text, seconds in found.items():
            self.stdout.write(f"  {text:15s} {seconds * 1000:8.0f} ms")
