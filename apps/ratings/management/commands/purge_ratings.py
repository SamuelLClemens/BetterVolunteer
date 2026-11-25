"""Management command: delete red flags that have ended and any record about a person who is now under 18 (RT1). Nothing shows an ended flag any more, so this is data minimisation, not correctness; safe to run more than once a day. The go-live session adds it to the daily jobs before the switch goes on."""

from django.core.management.base import BaseCommand

from apps.ratings import records


class Command(BaseCommand):
    help = "Delete red flags past their months and records about anyone now under 18."

    def handle(self, *args, **options):
        flags, young = records.purge()
        self.stdout.write(
            f"{flags} ended red flags and {young} records about people under 18 deleted"
        )
