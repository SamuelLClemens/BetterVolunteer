"""Keeping replies no longer than needed (slice SO3): replies to a social are deleted `reply_keep_days` after it started (item 364). The social itself, a business's record, stays."""

from datetime import timedelta

from django.utils import timezone

from . import config
from .models import Reply


def run():
    """Delete the old replies; returns how many."""
    cutoff = timezone.now() - timedelta(days=config.keep_days())
    deleted, _by_table = Reply.objects.filter(social__starts_at__lt=cutoff).delete()
    return deleted
