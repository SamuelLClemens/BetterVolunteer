"""The one reader of what the professional side shows (G11): verified hours by skill and by cause, endorsed skills, accepted recommendations, badges and level. Every figure is a sum or a count of the member's own verified rows and accepted endorsements. It never reads a rating, a flag or a reliability number (RT1: `apps.ratings.records` is the only door to those), never names a nonprofit beside a recommendation, and computes only the parts it is asked for, so no template can leak one it was not given."""

from collections import defaultdict
from dataclasses import dataclass

from django.db.models import Count, Sum

from apps.events import causes as cause_list
from apps.events import skills as skill_list
from apps.events.models import EventCause, RoleSkill, SignUp
from apps.hours.models import HourEntry
from apps.levels import services as levels
from apps.profiles import badges
from apps.ratings import endorse
from apps.social import invite

from . import parts


@dataclass(frozen=True)
class Hours:
    """Verified time in all, then split by skill (from the role a member joined a day as) and by cause (from the day). A day can carry more than one skill or cause, so a split does not add up to the total; hours logged by hand carry neither."""

    minutes: int
    days: int
    nonprofits: int
    skills: tuple  # (label, minutes), most first
    causes: tuple  # (label, minutes), most first

    @property
    def hours(self):
        return self.minutes // 60

    @property
    def is_empty(self):
        return not self.minutes


@dataclass(frozen=True)
class Recognition:
    level_name: str
    level_number: int
    badges: tuple  # (badge label, tier label)


@dataclass(frozen=True)
class Record:
    """The parts asked for; a part not asked for is None."""

    name: str  # "" unless the reader was asked for the name
    hours: Hours | None
    skills: tuple | None  # (label, how many endorsed), most first
    recommendations: tuple | None  # (text, first name, role)
    recognition: Recognition | None

    @property
    def is_empty(self):
        return not any(
            (
                self.hours and not self.hours.is_empty,
                self.skills,
                self.recommendations,
                self.recognition,
            )
        )


def _verified(user):
    return HourEntry.objects.filter(user=user, status="verified")


def _split(user, rows):
    """({skill key: minutes}, {cause slug: minutes}) from the verified rows that sit on a volunteer day."""
    entries = list(rows.filter(event__isnull=False).values_list("event_id", "minutes"))
    by_event = defaultdict(int)
    for event_id, minutes in entries:
        by_event[event_id] += minutes
    role_of = dict(
        SignUp.objects.filter(user=user, event_id__in=by_event, role__isnull=False).values_list(
            "event_id", "role_id"
        )
    )
    skills_of = defaultdict(list)
    for role_id, skill in RoleSkill.objects.filter(role_id__in=set(role_of.values())).values_list(
        "role_id", "skill"
    ):
        skills_of[role_id].append(skill)
    causes_of = defaultdict(set)
    for cause, event_id in EventCause.objects.filter(event_id__in=by_event).values_list(
        "cause", "event_id"
    ):
        causes_of[event_id].add(cause)
    per_skill, per_cause = defaultdict(int), defaultdict(int)
    for event_id, minutes in by_event.items():
        for skill in skills_of[role_of.get(event_id)]:
            per_skill[skill] += minutes
        for cause in causes_of[event_id]:
            per_cause[cause] += minutes
    return per_skill, per_cause


def hours_of(user):
    """The member's verified time, in a handful of queries; pending, declined and withdrawn hours never count."""
    rows = _verified(user)
    total = rows.aggregate(n=Sum("minutes"), orgs=Count("org", distinct=True))
    days = rows.values("worked_on").distinct().count()
    per_skill, per_cause = _split(user, rows)

    def ranked(found, label):
        return tuple(
            (label(key), minutes)
            for key, minutes in sorted(found.items(), key=lambda item: (-item[1], item[0]))
        )

    return Hours(
        minutes=total["n"] or 0,
        days=days,
        nonprofits=total["orgs"],
        skills=ranked(per_skill, skill_list.label),
        causes=ranked(per_cause, cause_list.label),
    )


def recognition_of(user):
    """The level the verified minutes reach and the badges earned at their highest tier."""
    minutes = _verified(user).aggregate(n=Sum("minutes"))["n"] or 0
    dates = _verified(user).values_list("worked_on", flat=True).distinct()
    values = badges.values_for(dates)
    values["people_invited"] = invite.people_joined(user)  # the Connector badge (C12)
    standing = levels.standing_for(minutes)
    return Recognition(
        level_name=standing.level.display_name,
        level_number=standing.level.number,
        badges=tuple((item.badge.label, item.tier.label) for item in badges.earned(values)),
    )


def build(user, wanted, name=""):
    """The record of `user` for the parts in `wanted` (keys of parts.PARTS), limited to the parts that may show now (recommendations only while their switch is on). A part outside it is None and never computed."""
    wanted = set(wanted) & set(parts.available())
    accepted = (
        endorse.public_view(user) if wanted & {parts.ENDORSEMENTS, parts.RECOMMENDATIONS} else None
    )
    return Record(
        name=name,
        hours=hours_of(user) if parts.HOURS in wanted else None,
        skills=tuple(accepted["skills"]) if parts.ENDORSEMENTS in wanted and accepted else None,
        recommendations=(
            tuple((r["text"], r["name"], r["role"]) for r in accepted["recommendations"])
            if parts.RECOMMENDATIONS in wanted and accepted
            else None
        ),
        recognition=recognition_of(user) if parts.RECOGNITION in wanted else None,
    )
