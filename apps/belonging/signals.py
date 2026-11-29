"""The one receiver of this slice (SO2): when a check-out is saved, the member's recap is made. It tests the switch before anything else, so with recaps off a check-out or a check-in costs no query here."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.checkin.models import CheckIn

from . import config, recaps


@receiver(post_save, sender=CheckIn)
def made_a_recap_at_check_out(sender, instance, **kwargs):
    if not config.recaps_enabled() or instance.checked_out_at is None:
        return
    recaps.make(instance)
