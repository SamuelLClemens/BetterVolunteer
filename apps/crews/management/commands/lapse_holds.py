"""Management command: mark held places whose time has passed as lapsed, tell the people and offer the places to the waiting lists (slice SO1). A place stops counting the moment its time passes, whether or not this has run; it also rides on notify_openings. Safe to run any number of times."""

from django.core.management.base import BaseCommand

from apps.crews import holds


class Command(BaseCommand):
    help = "Lapse the places held for crews and buddies whose time has passed."

    def handle(self, *args, **options):
        self.stdout.write(f"{holds.lapse_due()} held places lapsed")
