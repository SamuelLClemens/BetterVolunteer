"""The opportunities of one page of results, each with the reasons it shows (near you, your cause, your skill, online) written from the filters in use and the member's declared skills. Fixed number of queries per page: the ids, the rows, the skills of those rows."""

from dataclasses import dataclass, field

from django.db.models import Count
from django.utils.translation import gettext as _

from apps.crews import holds
from apps.events import causes, skills
from apps.events.models import Event, RoleSkill
from apps.nearme import places
from apps.orgs.enrich import cardlogo

from . import config, query

KM_PER_MILE = 1.609344


def distance_text(km, unit):
    """ "12 mi" or "7 km", with the words nearme already translates."""
    if unit == "mi":
        return (
            _("%(n)d mi") % {"n": round(km / KM_PER_MILE)}
            if km >= KM_PER_MILE / 2
            else _("under 1 mi")
        )
    return _("%(n)d km") % {"n": round(km)} if km >= 0.5 else _("under 1 km")


@dataclass
class Card:
    event: Event
    why: list = field(default_factory=list)
    wanted: list = field(default_factory=list)  # labels of the skills its roles ask for
    km: float | None = None
    away: str = ""


@dataclass
class Page:
    cards: list
    total: int
    page: int
    pages: int


def _declared(user):
    if not user.is_authenticated:
        return set()
    from apps.profiles import skilllist  # noqa: PLC0415  (profiles imports events)

    return set(skilllist.declared(user))


def build(find, scope, user):
    """One page of results for the filters, in the order the filters give."""
    size = config.settings().page_size
    rows = query.apply(query.base(find.market), find, scope)
    total = rows.order_by().count()
    pages = min(max(1, -(-total // size)), config.settings().max_pages)
    page = min(find.page, pages)
    ids = list(
        query.order(rows, find).values_list("pk", flat=True)[(page - 1) * size : page * size]
    )
    return Page(for_ids(ids, find, user), total, page, pages)


def for_ids(ids, find, user):
    """The cards of these opportunities, in this order."""
    found = {
        event.pk: event
        for event in holds.annotate_held(
            Event.objects.filter(pk__in=ids)
            .select_related("org")
            .prefetch_related("causes")
            .annotate(taken=Count("signups"))
        )
    }
    cardlogo.attach(found.values())
    by_event = {}
    for event_id, key in RoleSkill.objects.filter(role__event_id__in=ids).values_list(
        "role__event_id", "skill"
    ):
        by_event.setdefault(event_id, []).append(key)
    mine = _declared(user)
    return [_card(found[pk], find, by_event.get(pk, []), mine) for pk in ids if pk in found]


def _card(event, find, named, mine):
    card = Card(event)
    if find.place and event.pinnable:
        card.km = places.distance_km(
            find.place.latitude, find.place.longitude, float(event.latitude), float(event.longitude)
        )
        card.away = distance_text(card.km, find.unit)
        card.why.append(
            _("%(distance)s from %(place)s") % {"distance": card.away, "place": find.place.label}
        )
    elif find.online and event.remote:
        card.why.append(_("Online, from anywhere"))
    chosen = [slug for slug in event.cause_slugs if slug in find.cause]
    for slug in chosen[:2]:
        card.why.append(_("Your cause: %(cause)s") % {"cause": causes.label(slug)})
    skill_hits = [key for key in named if key in find.skill or key in mine]
    for key in skill_hits[:2]:
        card.why.append(_("Needs your skill: %(skill)s") % {"skill": skills.label(key)})
    card.wanted = [str(skills.label(key)) for key in dict.fromkeys(named)][:3]
    if not card.why:
        card.why.append(
            _("Coming up soon") if not event.ongoing else _("Open for you to join any time")
        )
    return card
