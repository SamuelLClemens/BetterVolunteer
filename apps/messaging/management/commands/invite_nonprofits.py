"""Email each unclaimed nonprofit that has messages waiting, once, at the public contact address its own site publishes (slice M2). Safe to run again: a nonprofit already invited is skipped, and the day's email ceiling is kept."""

from django.core.management.base import BaseCommand

from apps.messaging import config, queue


class Command(BaseCommand):
    help = __doc__

    def handle(self, *args, **options):
        if not config.enabled():
            self.stdout.write("messaging is off: no invitations sent")
            return
        result = queue.invite_all()
        self.stdout.write(
            "invitations: "
            + (", ".join(f"{k} {v}" for k, v in sorted(result.items())) or "none waiting")
        )
