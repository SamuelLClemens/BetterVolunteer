"""Sponsored volunteer days and quests (slice BZ3; legal items 169 and 170, OFF): who may see a sponsor, which sponsors are live today, the rules staff meet when they record one, and the list a business page shows. Staff record a sponsored item in the admin after the owner agreed the terms outside the site; no price is stored. A page draws a sponsor only through `sponsors/_sponsored.html`, which always carries the word Sponsored."""

from django.conf import settings
from django.utils import timezone

from apps.events import services as days
from apps.events.models import Event
from apps.orgs import metros
from apps.quests import config as quests
from apps.quests import minors

from . import adfree, config
from .models import SponsoredItem

DAY, QUEST, GOAL = SponsoredItem.DAY, SponsoredItem.QUEST, SponsoredItem.GOAL
LIVE_CAP = 500  # the most live sponsored items read for one request
LIST_CAP = 12  # the most days, and the most quests, a business page lists


def known_quests(country):
    """{quest id: (label, text)} of the quests that exist in `country`: every skill quest and the seasonal ones of that country."""
    now = quests.settings()
    return {
        item["id"]: (item["label"], item["text"]["label"])
        for item in (*now.seasonal, *now.skills)
        if country in item.get("countries", [country])
    }


def may_show(user, kind):
    """May a sponsor of this kind be drawn for this viewer (`user` may be None or anonymous)? Its own switch must be on and so must the Sponsored slots switch of S1 (only the sandbox waives that: it keeps ads off and still shows its made-up sponsors); a signed-in minor and an ad-free member are never shown one."""
    now = config.switches()
    own = {
        DAY: now.sponsored_days_enabled,
        QUEST: now.sponsored_quests_enabled,
        GOAL: now.sponsored_goals_enabled,
    }
    if not own.get(kind, False):
        return False
    if not (now.ads_enabled or getattr(settings, "BV_SANDBOX", False)):
        return False
    if user is not None and user.is_authenticated:
        return not (minors.is_minor(user) or adfree.is_ad_free(user))
    return True


def _key(row):
    """What a sponsored item sponsors: a day's event id, a quest's id or a metro's id."""
    return {DAY: row.event_id, QUEST: row.quest, GOAL: row.metro}[row.kind]


def live(kind, today):
    """{target key: SponsoredItem} that are live on `today` (a day's event id, a quest's id or a metro's id), the earliest start first; a target has at most one live sponsor."""
    rows = SponsoredItem.objects.filter(
        kind=kind,
        active=True,
        starts_on__lte=today,
        ends_on__gte=today,
        business__status="approved",
    ).select_related("business")
    if kind == DAY:
        rows = rows.filter(host_agreed=True)
    found = {}
    for row in rows.order_by("starts_on", "pk")[:LIVE_CAP]:
        found.setdefault(_key(row), row)
    return found


def _live(request, kind):
    """The live sponsors for this viewer, read once for each request and kind; empty at no cost while the viewer may not see one."""
    cache = getattr(request, "_sponsored_items", None)
    if cache is None:
        cache = request._sponsored_items = {}
    if kind not in cache:
        user = getattr(request, "user", None)
        cache[kind] = live(kind, timezone.localdate()) if may_show(user, kind) else {}
    return cache[kind]


def for_day(request, event_id):
    """The live sponsor of this volunteer day for this viewer, or None."""
    return _live(request, DAY).get(event_id)


def for_quest(request, key):
    """The live sponsor of this quest for this viewer, or None."""
    return _live(request, QUEST).get(key)


def for_goal(request, metro_id):
    """The live sponsor of this metro's monthly thermometer for this viewer, or None."""
    return _live(request, GOAL).get(metro_id)


def listing(business, user):
    """What this business sponsors right now, for its page: {"days": [Event], "quests": [(id, label, text)]}, or None when nothing may show."""
    today = timezone.localdate()
    shown = {"days": [], "quests": []}
    if may_show(user, DAY):
        ids = SponsoredItem.objects.filter(
            business=business,
            kind=DAY,
            active=True,
            host_agreed=True,
            starts_on__lte=today,
            ends_on__gte=today,
        ).values("event_id")
        shown["days"] = list(
            days.upcoming(days.listed().filter(pk__in=ids)).filter(status="published")[:LIST_CAP]
        )
    if may_show(user, QUEST):
        names = known_quests(business.country)
        rows = SponsoredItem.objects.filter(
            business=business, kind=QUEST, active=True, starts_on__lte=today, ends_on__gte=today
        ).order_by("starts_on", "pk")[:LIST_CAP]
        shown["quests"] = [(row.quest, *names[row.quest]) for row in rows if row.quest in names]
    return shown if shown["days"] or shown["quests"] else None


def days_of(business, low, high):
    """The volunteer days this business sponsors that start between `low` and `high`, for the dots on its dashboard calendar; none while sponsored days are off."""
    if not may_show(None, DAY):
        return []
    today = timezone.localdate()
    ids = SponsoredItem.objects.filter(
        business=business,
        kind=DAY,
        active=True,
        host_agreed=True,
        starts_on__lte=today,
        ends_on__gte=today,
    ).values("event_id")
    return list(Event.objects.filter(pk__in=ids, starts_at__gte=low, starts_at__lt=high))


def problems(item):
    """{field: sentence} of what is wrong with a sponsored item staff are saving: an empty dict when it may be saved."""
    if item.business_id is None:
        return {"business": "Choose the business that sponsors."}
    business, found = item.business, {}
    if business.kind != "business":
        found["business"] = "A nonprofit cannot sponsor: choose a business."
    if item.starts_on and item.ends_on and item.ends_on < item.starts_on:
        found["ends_on"] = "The last day is before the first."
    if item.kind == DAY:
        if item.event_id is None:
            found["event"] = "Choose the volunteer day."
        elif item.event.country != business.country:
            found["event"] = "The day is in another country than the business."
    elif item.kind == QUEST:
        if item.quest not in known_quests(business.country):
            found["quest"] = "Choose a quest that exists in the business's country."
    elif item.kind == GOAL:
        if metros.get(item.metro, business.country) is None:
            found["metro"] = "Choose a metro of the business's country (data/metros.json)."
    else:
        found["kind"] = "Choose a volunteer day, a quest or a community goal."
    if item.active and not found:
        found.update(_not_live(item, business))
    return found


def _not_live(item, business):
    """Why this item may not be switched on yet, if it may not."""
    if not business.is_approved:
        return {"active": "Only an approved business can have a live sponsored item."}
    if item.kind == DAY and not item.host_agreed:
        return {
            "host_agreed": "Tick this once the nonprofit that holds the day has agreed to name the sponsor."
        }
    others = SponsoredItem.objects.filter(kind=item.kind, active=True).exclude(pk=item.pk)
    others = others.filter(
        **{
            DAY: {"event_id": item.event_id},
            QUEST: {"quest": item.quest},
            GOAL: {"metro": item.metro},
        }[item.kind]
    )
    if others.exists():
        return {"active": "This already has a live sponsor: end that one first."}
    return {}
