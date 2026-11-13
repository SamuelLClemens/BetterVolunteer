"""A member's skills three ways (OP1): declared by the member, endorsed by nonprofits (C8, accepted ones only) and used (verified days on a role that asked for the skill), and the skill-alert choice."""

from collections import defaultdict

from django.db import transaction

from apps.events import skills
from apps.events.models import RoleSkill, SignUp
from apps.hours.models import HourEntry
from apps.ratings import endorse

from .models import MemberSkill
from .services import profile_for


def declared(user):
    return list(MemberSkill.objects.filter(user=user).values_list("skill", flat=True))


def used(user):
    """{skill key: number of verified days} for days on a role that asked for the skill, either way; pending, declined and withdrawn hours never count."""
    days = defaultdict(set)
    rows = HourEntry.objects.filter(user=user, status="verified", event__isnull=False)
    worked = defaultdict(set)
    for event_id, day in rows.values_list("event_id", "worked_on"):
        worked[event_id].add(day)
    roles = dict(
        SignUp.objects.filter(user=user, event_id__in=worked, role__isnull=False).values_list(
            "event_id", "role_id"
        )
    )
    by_role = defaultdict(list)
    for role_id, skill in RoleSkill.objects.filter(role_id__in=set(roles.values())).values_list(
        "role_id", "skill"
    ):
        by_role[role_id].append(skill)
    for event_id, role_id in roles.items():
        for skill in by_role[role_id]:
            days[skill] |= worked[event_id]
    return {skill: len(found) for skill, found in days.items()}


def view(user):
    """What the page shows: three lists of (label, count or None), the alert choice and the groups for the form."""
    own = declared(user)
    endorsed = endorse.public_view(user)
    counts = used(user)
    return {
        "declared": [skills.label(key) for key in own],
        "endorsed": endorsed["skills"] if endorsed else [],
        "used": sorted(
            ((skills.label(k), n) for k, n in counts.items()), key=lambda x: (-x[1], str(x[0]))
        ),
        "alerts": profile_for(user).skill_alerts,
        "chosen": set(own),
        "groups": skills.groups(),
    }


@transaction.atomic
def save(user, keys, alerts):
    """Replace the member's declared skills with the valid ones among `keys` and store the alert choice."""
    keep = [key for key in dict.fromkeys(keys) if skills.valid(key)]
    MemberSkill.objects.filter(user=user).exclude(skill__in=keep).delete()
    for key in keep:
        MemberSkill.objects.get_or_create(user=user, skill=key)
    profile = profile_for(user)
    profile.skill_alerts = bool(alerts) and bool(keep)
    profile.save(update_fields=["skill_alerts"])
    return profile
