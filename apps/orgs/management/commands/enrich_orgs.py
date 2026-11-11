"""Enrich a few nonprofits of one city from the free sources (R3): `manage.py enrich_orgs US|IL --city "<city>" --limit 20 [--index <IRS index csv>] [--site]`. Never the whole register: a city at a time, the biggest and most active first, stopped by the database ceiling."""

import json
import urllib.parse
from collections import defaultdict

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.orgs.enrich import irs990, ranking, run, sources
from apps.orgs.enrich.config import USER_AGENT, settings
from apps.orgs.models import Enrichment, RegistryEntry, RegistryStatus
from apps.orgs.registry import size

MAX_LIMIT = 500


def _il_order(city):
    """Israeli amuta numbers of one city, the biggest income first (the city's rows are read with two columns only, then sorted here: the source puts empty incomes first)."""
    query = urllib.parse.urlencode(
        {
            "resource_id": sources.AMUTOT,
            "limit": 30000,
            "fields": "מספר עמותה,מחזור כספי (הכנסות),כמות מתנדבים",
            "filters": json.dumps({"כתובת - ישוב": city}),
        }
    )
    data = sources._json(f"{sources.DATAGOV}?{query}", 60)
    rows = ((data or {}).get("result") or {}).get("records") or []
    rows = [r for r in rows if r.get("מספר עמותה")]
    rows.sort(key=lambda r: (-(r.get("מחזור כספי (הכנסות)") or 0), -(r.get("כמות מתנדבים") or 0)))
    return [str(r["מספר עמותה"]) for r in rows]


class Command(BaseCommand):
    help = "Enrich the biggest unenriched nonprofits of one city (never a bulk import)."

    def add_arguments(self, parser):
        parser.add_argument("country", choices=["US", "IL"])
        parser.add_argument(
            "--city",
            required=True,
            help='as the register writes it ("Austin, TX"; Hebrew for Israel)',
        )
        parser.add_argument("--limit", type=int, default=20)
        parser.add_argument("--index", help="US: an IRS index_<year>.csv saved on this machine")
        parser.add_argument("--year", default="2025", help="US: the IRS year of that index")
        parser.add_argument(
            "--pool",
            type=int,
            default=1500,
            help="US: how many candidates are sized by revenue before the biggest --limit are taken (default 1500; about 0.1 s each)",
        )
        parser.add_argument(
            "--site",
            action="store_true",
            help="also read each nonprofit's own homepage and copy its two pictures",
        )
        parser.add_argument(
            "--dry-run", action="store_true", help="list who would be enriched and write nothing"
        )

    def handle(self, *args, **opts):
        country, limit = opts["country"], min(opts["limit"], MAX_LIMIT)
        cfg = settings()
        self.stdout.write(f"Crawler identity: {USER_AGENT}")
        sizes = size.read_bytes()
        if sizes and sizes[0] / size.MB >= cfg.batch_ceiling_mb:
            raise CommandError(
                f"The database is {sizes[0] // size.MB} MB: past the {cfg.batch_ceiling_mb} MB ceiling. Nothing was enriched."
            )
        done = set(Enrichment.objects.filter(country=country).values_list("identifier", flat=True))
        entries = RegistryEntry.objects.filter(
            country=country, status=RegistryStatus.ACTIVE, city__iexact=opts["city"]
        )
        names = dict(entries.values_list("identifier", "name"))
        started = timezone.now()
        if country == "IL":
            order = [n for n in _il_order(opts["city"]) if n in names and n not in done][:limit]
            filings = {}
        else:
            if not opts["index"]:
                raise CommandError(
                    "United States batches need --index <IRS index csv> (download index_<year>.csv once from apps.irs.gov/pub/epostcard/990/xml/<year>/)."
                )
            index = irs990.load_index(opts["index"])
            have = [(ein, index[ein]) for ein in names if ein in index and ein not in done]
            # Candidates: full Form 990 filers (over $200,000 in receipts) newest filing first, then 990-EZ; at most --pool of them.
            have.sort(key=lambda item: (item[1][2] != "990", item[1][3]))
            have = have[: opts["pool"]]
            self.stdout.write(f"Sizing {len(have)} candidates by revenue (ProPublica) ...")
            order = ranking.by_size(
                [ein for ein, _ in have],
                lambda ein: sources.propublica(ein, timeout=10),
                lambda n: self.stdout.write(
                    f"  {n} of them could not be sized (no revenue known)."
                ),
            )[:limit]
            filings = dict(have)
        self.stdout.write(f"{len(order)} nonprofits chosen in {opts['city']} ({country}).")
        if opts["dry_run"]:
            for number in order:
                self.stdout.write(f"  {number} {names[number]}")
            return
        parsed = self._read_filings(order, filings, opts["year"]) if country == "US" else {}
        ok = empty = down = 0
        for number in order:
            row = run.enrich(
                country,
                number,
                names[number],
                site=opts["site"],
                irs=parsed.get(number),
                timeout=15,
            )
            if row is None:
                down += 1
            elif row.state == "ok":
                ok += 1
            else:
                empty += 1
        seconds = (timezone.now() - started).total_seconds()
        self.stdout.write(
            f"Done in {seconds:.0f} s: {ok} with content, {empty} empty, {down} source did not answer."
        )
        self.stdout.write(f"Database after: {size.describe(size.read())}")

    def _read_filings(self, order, filings, year):
        """{EIN: parsed 990} for the chosen numbers, opening each IRS archive once."""
        by_batch = defaultdict(list)
        for ein in order:
            object_id, batch = filings[ein][:2]
            by_batch[batch].append((ein, object_id))
        parsed = {}
        for batch, items in by_batch.items():
            archive, stream = irs990.open_batch(year, batch)
            for ein, object_id in items:
                try:
                    parsed[ein] = irs990.parse(irs990.read_filing(archive, stream, object_id))
                except (KeyError, OSError, ValueError):
                    continue
        return parsed
