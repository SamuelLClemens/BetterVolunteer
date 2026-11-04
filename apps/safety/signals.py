"""When an account is deleted, its profile and images go with it; reports and hide lines about them stay, with the item link cleared (a foreign key set to null) and the free-text notes erased, so nothing personal is kept (E3a; legal item 37)."""

from django.db.models.signals import pre_delete
from django.dispatch import receiver

from apps.media.models import Image
from apps.profiles.models import Profile

from .models import HideLine, Report


@receiver(pre_delete, sender=Profile)
@receiver(pre_delete, sender=Image)
def forget_notes(sender, instance, **kwargs):
    """Runs while the rows still point at the item, before the database clears the link."""
    field = sender._meta.model_name
    Report.objects.filter(**{field: instance}).update(note="")
    HideLine.objects.filter(**{field: instance}).update(note="")
