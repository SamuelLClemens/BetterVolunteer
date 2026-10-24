"""Management command: download a country's official nonprofit list and load it into the registry table (monthly refresh)."""

import itertools
import time
import zipfile

from django.core.management.base import BaseCommand, CommandError

from apps.orgs.registry import ADAPTERS, adapter_for, loader


class Command(BaseCommand):
    help = (
        "Download the official register for a country (US: IRS Publication 78; IL: Registrar of Amutot) "
        "and bring the registry table in line with it. Safe to run again: unchanged rows are not rewritten."
    )

    def add_arguments(self, parser):
        parser.add_argument("country", help="ISO country code: " + ", ".join(sorted(ADAPTERS)))
        parser.add_argument(
            "--file",
            help="read this local copy instead of downloading (a Pub 78 zip or text file, or a saved JSON list)",
        )
        parser.add_argument(
            "--limit", type=int, help="read only the first N organizations (a trial run)"
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="count what would change; write nothing"
        )
        parser.add_argument(
            "--force", action="store_true", help="allow removing more than half of the stored rows"
        )

    def handle(self, *args, country, file=None, limit=None, dry_run=False, force=False, **options):
        adapter = adapter_for(country.upper())
        if adapter is None:
            raise CommandError(
                f"No adapter for {country!r}. Countries with one: {', '.join(sorted(ADAPTERS))}."
            )
        started = time.monotonic()
        self.stdout.write(f"Loading {adapter.country} from {file or adapter.source_url} ...")
        rows = adapter.fetch(file)
        if limit:
            rows, force = (
                itertools.islice(rows, limit),
                True,
            )  # a partial list would look like a shrunk register
        try:
            counts = loader.load(adapter, rows, dry_run=dry_run, force=force)
        except loader.LoadError as error:
            raise CommandError(str(error)) from error
        except (
            OSError,
            ValueError,
            zipfile.BadZipFile,
        ) as error:  # no network, a changed address, a damaged file
            raise CommandError(
                f"Could not read the list ({error}). Nothing was removed; run it again later."
            ) from error
        verb = "Would change" if dry_run else "Done"
        self.stdout.write(
            self.style.SUCCESS(
                f"{verb} in {time.monotonic() - started:.0f}s: {counts.read} read, {counts.added} added, "
                f"{counts.changed} changed, {counts.unchanged} unchanged, {counts.removed} removed."
            )
        )
