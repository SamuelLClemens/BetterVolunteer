"""Print the shortlist of one launch metro (slice SU1): the unclaimed nonprofits most likely to use volunteers, best first, with the score, the cause and whether an enriched page and a public contact address exist. Register names only; no address is printed. Read-only."""

from django.core.management.base import BaseCommand, CommandError

from apps.orgs import metros, shortlist


class Command(BaseCommand):
    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument("metro", help="a metro id of data/metros.json, for example nyc or tlv")
        parser.add_argument("--limit", type=int, default=None, help="list at most this many")

    def handle(self, *args, metro, limit, **options):
        found = metros.get(metro)
        if found is None:
            raise CommandError(
                f"unknown metro {metro}: " + ", ".join(m.id for m in metros.all_metros())
            )
        rows = shortlist.shortlist(found, limit)
        self.stdout.write(f"{found.name} ({found.country}): {len(rows)} on the shortlist")
        for rank, c in enumerate(rows, 1):
            flags = ("page " if c.has_page else "") + ("address" if c.has_address else "")
            self.stdout.write(
                f"{rank:>3} {c.score:>3} {c.cause or '-':<13}{c.identifier:<11}{c.name[:50]:<52}{c.city[:24]:<26}{flags}"
            )
