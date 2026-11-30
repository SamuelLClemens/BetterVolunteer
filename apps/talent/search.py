"""Talent search (TL1): who may search for which organization, and the members they find. A search starts from the members who turned on this side's flag, never from every member; it drops a closed account, a hidden profile and a minor, and it matches each filter against the very record the searcher will read (G11's reader, limited to the parts the member chose for this side), so a part the member does not show can never match. It never reads a rating, a flag or a reliability number."""

from dataclasses import dataclass

from apps.events import causes as cause_list
from apps.events import skills as skill_list
from apps.orgs import metros
from apps.orgs import services as orgs
from apps.professional import access, record
from apps.profiles.models import MemberSkill
from apps.quests import minors

from . import choices, config
from .models import Openness

SEARCHERS = {
    config.EMPLOYER: ("business", ("owner", "admin")),
    config.NONPROFIT: ("nonprofit", ("owner", "admin", "coordinator")),
}
FILTERS = ("skill", "cause", "hours", "area")  # never age, gender, religion, origin or disability


def searcher(user, slug):
    """(organization, side) when `user` may search for the organization with this slug now; None otherwise. Employers are the owners and admins of an approved business, nonprofits the owners, admins and coordinators of an approved nonprofit (owner items 430 and 431)."""
    if not user.is_authenticated or not user.is_active:
        return None
    mine = orgs.membership_by_slug(user, slug)
    if mine is None or mine.org.status != "approved":
        return None
    for side, (kind, roles) in SEARCHERS.items():
        if mine.org.kind == kind and mine.role in roles and config.enabled(side):
            return mine.org, side
    return None


@dataclass(frozen=True)
class Filters:
    skill: str = ""
    cause: str = ""
    hours: int = 0
    area: str = ""

    @classmethod
    def read(cls, data, country):
        """The filters from a query, each dropped when it is not a known value."""
        skill = data.get("skill", "")
        cause = data.get("cause", "")
        area = data.get("area", "")
        try:
            hours = max(int(data.get("hours", "") or 0), 0)
        except ValueError:
            hours = 0
        return cls(
            skill=skill if skill_list.valid(skill) else "",
            cause=cause if cause_list.valid(cause) else "",
            hours=min(hours, 100000),
            area=area if metros.get(area, country) else "",
        )


@dataclass(frozen=True)
class Result:
    ref: str
    name: str
    area: str  # the metro's name, "" unless the member shares it
    record: record.Record
    declared: tuple | None  # declared skill names: nonprofits only


def _declared(user):
    keys = MemberSkill.objects.filter(user=user).values_list("skill", flat=True)
    return tuple(skill_list.label(key) for key in keys if skill_list.valid(key))


def matches(filters, found):
    """True when the result answers every filter given, reading only what the result shows."""
    rec = found.record
    if filters.skill:
        shown = [str(label) for label, _n in (rec.hours.skills if rec.hours else ())]
        shown += [str(label) for label, _n in (rec.skills or ())]
        shown += [str(label) for label in (found.declared or ())]
        if str(skill_list.label(filters.skill)) not in shown:
            return False
    if filters.cause:
        shown = [str(label) for label, _n in (rec.hours.causes if rec.hours else ())]
        if str(cause_list.label(filters.cause)) not in shown:
            return False
    if filters.hours and (rec.hours is None or rec.hours.hours < filters.hours):
        return False
    return not filters.area or found.area_id == filters.area


@dataclass(frozen=True)
class _Found(Result):
    area_id: str = ""


def candidates(org, side, viewer):
    """The opted-in rows a search may read: this side's flag on, the organization's country, an open account, never the searcher, newest choice first, at most `scan_limit`."""
    if not config.enabled(side):
        return Openness.objects.none()
    flag = "open_to_work" if side == config.EMPLOYER else "open_to_nonprofits"
    rows = Openness.objects.filter(**{flag: True}, user__is_active=True, user__country=org.country)
    rows = rows.exclude(user=viewer).select_related("user").order_by("-updated_at", "-id")
    return rows[: config.number("scan_limit")]


def findable(user):
    """A closed account, a hidden profile and a minor are never found."""
    return not access.withdrawn(user) and not minors.is_minor(user)


def result_for(row, side, country):
    """What this searcher may read of one member: the parts chosen for this side, the area and name only when shared."""
    user = row.user
    metro = metros.metro_of(country, user.city) if row.share_area and user.city else None
    name = user.display_name.strip() if row.show_name else ""
    return _Found(
        ref=row.ref,
        name=name,
        area=metro.name if metro else "",
        record=record.build(user, choices.parts_for(row, side), name=name),
        declared=_declared(user) if side == config.NONPROFIT else None,
        area_id=metro.id if metro else "",
    )


def find(org, side, viewer, filters, page=1):
    """(results on this page, whether there are more). Empty while the side's switch is off."""
    size = config.number("results_per_page")
    first, wanted = (page - 1) * size, page * size + 1
    found = []
    for row in candidates(org, side, viewer):
        if not findable(row.user):
            continue
        result = result_for(row, side, org.country)
        if matches(filters, result):
            found.append(result)
            if len(found) >= wanted:
                break
    return found[first : first + size], len(found) > first + size
