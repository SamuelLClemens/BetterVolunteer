"""Hand a deleted account's organizations to the rest of the team before the account goes."""

from django.db.models.signals import pre_delete
from django.dispatch import receiver

from apps.accounts.models import User

from . import services


@receiver(pre_delete, sender=User)
def hand_over_organizations(sender, instance, **kwargs):
    services.hand_over(instance)
