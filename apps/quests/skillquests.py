"""Skill quests (GM1): for each skill a member declared on their profile, one verified volunteer day in a role that asks for that skill. Only verified days move one."""

from apps.events.models import RoleSkill
from apps.profiles.models import MemberSkill

from . import config
from .quest import Quest


def skill_quests(user):
    """The skill quests of data/quests.json whose skill the member declared, done or not."""
    declared = set(MemberSkill.objects.filter(user=user).values_list("skill", flat=True))
    wanted = [item for item in config.settings().skills if item["skill"] in declared]
    if not wanted:
        return ()
    used = set(
        RoleSkill.objects.filter(
            role__signups__user=user,
            role__event__hour_entries__user=user,
            role__event__hour_entries__status="verified",
        ).values_list("skill", flat=True)
    )
    return tuple(
        Quest(item["id"], item["label"], item["text"]["label"], item["skill"] in used)
        for item in wanted
    )
