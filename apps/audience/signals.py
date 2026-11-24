"""A silent block ends the connection (PV1): when a member blocks another (apps.messaging), whatever stands between them ends and each leaves the other's lists. The blocked member is told nothing."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.messaging.models import Block

from . import connections


@receiver(post_save, sender=Block, dispatch_uid="audience_block_ends_connection")
def block_ends_connection(sender, instance, created, **kwargs):
    if created:
        connections.end(instance.blocker_id, instance.blocked_id)
