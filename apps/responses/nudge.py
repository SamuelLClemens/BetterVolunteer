"""The nudge (slice N1): once a sign-up or role request has waited `nudge_after_days` with no answer, the nonprofit's owners, admins and coordinators get one notice for the organisation. Each request is nudged once, so a job that runs twice, or late, tells the team once."""

from datetime import timedelta

from django.utils import timezone

from apps.notify import services as notices
from apps.orgs.models import Membership

from . import config
from .kinds import RESPONSE_NUDGE
from .models import Intake
from .services import ANSWERERS


def send(now=None):
    """Make the notices. Returns (nonprofits nudged, notices made)."""
    cfg = config.settings()
    if not cfg.nudge_enabled:
        return 0, 0
    now = now or timezone.now()
    due = (
        Intake.objects.filter(
            response="",
            nudged_at__isnull=True,
            created_at__lte=now - timedelta(days=cfg.nudge_after_days),
            event__ends_at__gt=now,
            org__status="approved",
        )
        .exclude(event__status="cancelled")
        .select_related("org")
    )
    by_org = {}
    for intake in due:
        by_org.setdefault(intake.org, []).append(intake.pk)
    made = 0
    for org, ids in by_org.items():
        team = Membership.objects.filter(org=org, role__in=ANSWERERS).values_list(
            "user_id", flat=True
        )
        for user_id in team:
            if notices.send(
                user_id,
                RESPONSE_NUDGE,
                key=f"n{org.pk}-{now.date().isoformat()}",
                org=org.name,
                slug=org.slug,
                count=len(ids),
                days=cfg.nudge_after_days,
            ):
                made += 1
        Intake.objects.filter(pk__in=ids).update(nudged_at=now)
    return len(by_org), made
