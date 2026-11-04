"""Any way an image row goes (the account is deleted, the row is removed in code) takes its file with it once the change is saved (E1)."""

from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from . import store
from .models import Image


@receiver(post_delete, sender=Image)
def drop_file(sender, instance, **kwargs):
    """Deleting an account deletes its image rows; their files follow after the deletion commits, so a rolled-back deletion loses nothing."""
    if instance.key:
        key = instance.key
        transaction.on_commit(lambda: store.delete(key))
