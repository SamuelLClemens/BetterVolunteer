"""Hand a deleted account's organizations to the rest of the team before the account goes, and keep claim document files from outliving their rows."""

from django.db.models.signals import post_delete, pre_delete
from django.dispatch import receiver

from apps.accounts.models import User

from . import documents, services
from .models import ClaimDocument


@receiver(pre_delete, sender=User)
def hand_over_organizations(sender, instance, **kwargs):
    services.hand_over(instance)


@receiver(pre_delete, sender=User)
def delete_uploaded_documents(sender, instance, **kwargs):
    """Deleting an account deletes what the person gave the reviewer (their rows go; the files follow)."""
    for doc in ClaimDocument.objects.filter(uploaded_by=instance):
        doc.delete()


@receiver(post_delete, sender=ClaimDocument)
def drop_file(sender, instance, **kwargs):
    """Any way a row goes (taken back, account deleted, organization deleted in the admin) takes its file with it."""
    if instance.stored_as:
        documents.delete_file(instance.stored_as)
