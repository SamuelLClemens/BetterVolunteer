"""Management command: download a country's official nonprofit list and load it into the registry table (monthly refresh)."""

import itertools
import time
import zipfile

from django.core.management.base import BaseCommand, CommandError

from apps.orgs.registry import ADAPTERS, adapter_for, browse, gate, loader, size


class Command(BaseCommand):
    help = (
        "Download a country's official registers (US: IRS Publication 78, then the IRS EO BMF; IL: Registrar of Amutot "
        "with its public-benefit companies, then the Registrar of Endowments) and bring the registry table in line with them. "
        "Safe to run again: unchanged rows are not rewritten. The further open lists (US schools and libraries, Israeli "
        "authorities and institutions) are refused until data/registry_lists.json switches them on."
    )

    def add_arguments(self, parser):
        parser.add_argument("country", help="ISO country code: " + ", ".join(sorted(ADAPTERS)))
        parser.add_argument(
            "--source",
            help="load only this list of the country (US: pub78, bmf; IL: amutot, endowments; a further list only once switched on); default: every list that is on, in that order",
        )
        parser.add_argument(
            "--file",
            help="read this local copy instead of downloading (needs --source when the country has more than one list): "
            "a Pub 78 zip or text file, the folder of the four EO BMF files, or a saved JSON list",
        )
        parser.add_argument(
            "--limit",
            type=int,
            help="read only the first N organizations of each list (a trial run)",
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="count what would change; write nothing"
        )
        parser.add_argument(
            "--force", action="store_true", help="allow removing more than half of the stored rows"
        )

    def handle(
        self,
        *args,
        country,
        source=None,
        file=None,
        limit=None,
        dry_run=False,
        force=False,
        **options,
    ):
        adapter = adapter_for(country.upper())
        if adapter is None:
            raise CommandError(
                f"No adapter for {country!r}. Countries with one: {', '.join(sorted(ADAPTERS))}."
            )
        keys = [found.key for found in adapter.sources]
        if source and source not in keys:
            raise CommandError(
                f"{adapter.country} has no list {source!r}. Its lists: {', '.join(keys)}."
            )
        wanted = adapter.source(source) if source else None
        if wanted and wanted.gate and not gate.is_on(wanted.gate):
            raise CommandError(
                f"The list {wanted.key!r} is switched off: it loads nothing until legal item "
                f"{gate.legal_item(wanted.gate)} in docs/PLAN.md is answered and `enabled` is true "
                f"for {wanted.gate!r} in data/registry_lists.json."
            )
        keys = [found.key for found in adapter.live_sources]
        if file and not source and len(keys) > 1:
            raise CommandError(f"Say which list the file is with --source ({', '.join(keys)}).")
        before = size.read()
        self.stdout.write(f"Size before: {size.describe(before)}.")
        for found in [wanted] if wanted else adapter.live_sources:
            if not dry_run and (stop := size.room(size.read())):
                raise CommandError(stop)
            self._load(adapter, found, file, limit, dry_run, force)
            if not dry_run:
                browse.invalidate(adapter.country)  # the browse counts are read again after a load
        self.stdout.write(f"Size after: {size.describe(size.read())}.")

    def _load(self, adapter, source, file, limit, dry_run, force):
        started = time.monotonic()
        self.stdout.write(f"Loading {adapter.country} {source.key} from {file or source.url} ...")
        self.stdout.write(f"  Licence: {source.licence}")
        rows = adapter.fetch(file, source.key)
        if limit:
            rows, force = (
                itertools.islice(rows, limit),
                True,
            )  # a partial list would look like a shrunk register
        try:
            counts = loader.load(adapter, rows, dry_run=dry_run, force=force, source=source)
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
        held = f", {counts.skipped} held by another list" if counts.skipped else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{verb} in {time.monotonic() - started:.0f}s ({source.key}): {counts.read} read, {counts.added} added, "
                f"{counts.changed} changed, {counts.unchanged} unchanged, {counts.removed} removed{held}."
            )
        )
