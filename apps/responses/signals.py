"""Start and end the clock when people join, ask for a role or leave (slice N1). The rules in apps/events stay as they were; this only listens."""

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.events.models import Role, RoleEntry, SignUp

from . import services


@receiver(post_save, sender=SignUp, dispatch_uid="n1_signup_opened")
def signup_made(sender, instance, created, raw=False, **kwargs):
    if created and not raw:
        services.opened(instance.user, instance.event, "signup")


@receiver(post_save, sender=RoleEntry, dispatch_uid="n1_entry_opened")
def entry_made(sender, instance, created, raw=False, **kwargs):
    if created and not raw and instance.kind == "pending":
        services.opened(instance.user, instance.role.event, "role_request")


@receiver(post_delete, sender=SignUp, dispatch_uid="n1_signup_withdrawn")
def signup_left(sender, instance, **kwargs):
    services.withdrawn(instance.user_id, instance.event_id, "signup")


@receiver(post_delete, sender=RoleEntry, dispatch_uid="n1_entry_withdrawn")
def entry_left(sender, instance, **kwargs):
    event_id = Role.objects.filter(pk=instance.role_id).values_list("event_id", flat=True).first()
    if event_id:  # a deleted role takes its requests with it: nothing is left to withdraw
        services.withdrawn(instance.user_id, event_id, "role_request")
