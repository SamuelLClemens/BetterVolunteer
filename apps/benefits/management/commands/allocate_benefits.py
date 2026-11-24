"""manage.py allocate_benefits: the benefit engine's daily run (G5): expire held units, return what nobody will use, then, with the engine on, release each live offer's share for today and hold units for members. Prints counts only, never a name; safe to run twice."""

from django.core.management.base import BaseCommand

from apps.benefits import config, engine, ledger


class Command(BaseCommand):
    help = "Expire held units, return unused units, and (engine on) release and hold units for members."

    def handle(self, *args, **options):
        report = engine.run()
        if not report["on"]:
            self.stdout.write(
                "Benefits are off (data/benefits.json enabled is false): nothing released or held."
            )
        self.stdout.write(
            "Expired {expired}, returned {returned}, released {released}, held {held}.".format(
                **report
            )
        )
        if config.pool_enabled():
            self.stdout.write("Held {pooled} from the Community Pool.".format(**report))
        problems = ledger.audit()
        if problems:
            self.stdout.write(f"LEDGER MISMATCH on {len(problems)} offer(s): {sorted(problems)}")
        else:
            self.stdout.write("Ledger replay matches every offer.")
