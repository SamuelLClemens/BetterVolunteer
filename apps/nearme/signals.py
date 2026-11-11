"""Keep each nonprofit's city point current whenever the organization is saved (registration, edit, approval)."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.orgs.models import Organization

from . import services


@receiver(post_save, sender=Organization)
def keep_point(sender, instance, **kwargs):
    services.sync(instance)
