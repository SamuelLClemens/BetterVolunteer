"""Retry the deletion of provider sessions whose delete call failed (slice ID1): safe to run daily; does nothing while the provider is off."""

from django.core.management.base import BaseCommand

from apps.identity import config, rules
from apps.identity.models import IdentityCheck


class Command(BaseCommand):
    help = "Delete the provider's copy of every finished identity check it still holds."

    def handle(self, *args, **options):
        if not config.provider_on():
            self.stdout.write("Identity provider is off: nothing to do.")
            return
        left = (
            IdentityCheck.objects.filter(method="provider", provider_deleted_at__isnull=True)
            .exclude(state="pending")
            .exclude(reference="")
        )
        done = sum(1 for check in left if rules.delete_provider_copy(check))
        self.stdout.write(f"Deleted {done} provider sessions.")
