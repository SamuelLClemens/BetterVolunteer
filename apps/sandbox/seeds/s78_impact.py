"""Seed: the Impact panel and its monthly email (IM1). Sam Seasoned (1,280 verified hours, hours every few days) has daily view totals for his profile over the last 20 days, made up (Sam's profile is not even public: the sandbox only needs numbers to show). Maya Park, with three verified days, has none, so her panel reads "0 this month, 0 in all". Nobody else changes; the email itself is made by the Clock's notify_openings."""

from datetime import timedelta

from django.utils import timezone

from apps.profiles.models import ViewDay
from apps.sandbox import helpers
from apps.sandbox.registry import seed

COUNTS = [3, 0, 2, 5, 1, 0, 4, 2, 2, 6, 1, 0, 3, 3, 2, 1, 7, 2, 0, 4]  # made-up views, oldest first


@seed("Impact: daily view totals for the seasoned volunteer (IM1)", order=78)
def impact():
    sam = helpers.user("seasoned")
    today = timezone.now().date()
    for ago, count in zip(range(len(COUNTS), 0, -1), COUNTS, strict=True):
        if count:
            ViewDay.objects.update_or_create(
                owner=sam,
                kind="profile",
                item=0,
                day=today - timedelta(days=ago - 1),
                defaults={"count": count},
            )
