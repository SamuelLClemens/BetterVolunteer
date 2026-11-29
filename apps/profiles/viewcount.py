"""Daily view totals of a member's items (IM1; switch `views_enabled`, OFF until legal item 151a). A view adds one to the total for that item and that UTC day and stores nothing else: no viewer, address, session, cookie or time of day. The owner's own views, link-preview fetchers and search bots are not counted."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F, Sum
from django.utils import timezone

from . import impactconfig
from .models import ViewDay

PROFILE = "profile"

# Words that mark a fetch by a program, not by a person (link previews, crawlers, scripts, headless browsers).
BOT_WORDS = (
    "bot",
    "crawl",
    "spider",
    "slurp",
    "preview",
    "facebookexternalhit",
    "whatsapp",
    "telegram",
    "slack",
    "discord",
    "curl",
    "wget",
    "python",
    "headless",
    "monitor",
    "uptime",
    "lighthouse",
)


def is_person(request):
    """True for a plain page load by a browser; a bot, a prefetch, a HEAD request or no User-Agent at all is not a view."""
    if request.method != "GET":
        return False
    meta = request.META
    if meta.get("HTTP_SEC_PURPOSE") or meta.get("HTTP_PURPOSE") or meta.get("HTTP_X_MOZ"):
        return False
    agent = meta.get("HTTP_USER_AGENT", "").lower()
    return bool(agent) and not any(word in agent for word in BOT_WORDS)


def record(request, owner_id, kind=PROFILE, item=0):
    """Add one view of the owner's item. Returns True when one was counted. Reads the request only to decide whether it is a person; nothing of it is kept."""
    if not impactconfig.views_enabled() or not is_person(request):
        return False
    viewer = request.user
    if viewer.is_authenticated and viewer.pk == owner_id:
        return False  # a member looking at their own page is not a view
    day = timezone.now().date()
    key = {"owner_id": owner_id, "kind": kind, "item": item, "day": day}
    try:
        with transaction.atomic():
            ViewDay.objects.get_or_create(**key)
    except IntegrityError:
        pass  # another request made the row first: the add below still counts
    ViewDay.objects.filter(**key).update(count=F("count") + 1)
    return True


def totals(owner, today, kind=PROFILE):
    """(views in the month `today` is in, views in all kept days) of the owner's items of that kind."""
    rows = ViewDay.objects.filter(owner=owner, kind=kind)
    month = rows.filter(day__year=today.year, day__month=today.month)
    return (month.aggregate(n=Sum("count"))["n"] or 0, rows.aggregate(n=Sum("count"))["n"] or 0)


def prune(today=None):
    """Delete totals older than the kept days (`views_keep_days`, legal item 253). Returns how many rows went."""
    today = today or timezone.now().date()
    cutoff = today - timedelta(days=impactconfig.number("views_keep_days"))
    return ViewDay.objects.filter(day__lt=cutoff).delete()[0]
