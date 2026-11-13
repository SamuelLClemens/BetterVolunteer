"""Skill alerts (OP1): a new role that asks for a skill tells the members in the same country who declared it and turned alerts on, at most the daily cap each, and once per role."""

from datetime import timedelta

from django.db.models import Count
from django.utils import timezone

from apps.notify import services as notices
from apps.notify.kinds import ROLE_SKILL
from apps.notify.models import Notice
from apps.profiles.models import MemberSkill

from . import skills
from .models import SignUp


def notify_role(role):
    """Make the notices for a new role; returns how many. Only required skills count, never a person already on the day or on the nonprofit's team."""
    event = role.event
    required = role.required
    if not required or event.is_cancelled or event.has_ended or not event.org.is_approved:
        return 0
    wanted = (
        MemberSkill.objects.filter(
            skill__in=required,
            user__is_active=True,
            user__country=event.country,
            user__member_profile__skill_alerts=True,
        )
        .exclude(user__memberships__org=event.org)
        .exclude(user__in=SignUp.objects.filter(event=event).values("user"))
        .values_list("user_id", flat=True)
        .distinct()
    )
    ids = list(wanted)
    recent = dict(
        Notice.objects.filter(
            user_id__in=ids, kind=ROLE_SKILL, created_at__gte=timezone.now() - timedelta(days=1)
        )
        .values_list("user_id")
        .annotate(n=Count("pk"))
    )
    made = 0
    for user_id in ids:
        if recent.get(user_id, 0) >= skills.alerts_per_day():
            continue
        shown = list(
            MemberSkill.objects.filter(user_id=user_id, skill__in=required).values_list(
                "skill", flat=True
            )
        )
        if notices.send(
            user_id,
            ROLE_SKILL,
            key=f"role-{role.pk}",
            event=event.pk,
            role=role.name,
            org=event.org.name,
            skills=shown,
        ):
            made += 1
    return made
