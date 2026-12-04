"""The first-steps quest (GM1): five onboarding steps, the first (profile) already done for every new member. It is a checklist that awards nothing (no stamp, no rhythm month, no level, no perk), so it never rewards a click; its last step is done by any verified hour (a check-in or hours logged by hand), and a member with one is established: the steps end."""

from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef, Subquery
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_noop as _

from apps.events.models import SignUp
from apps.hours.models import HourEntry
from apps.nearme.models import SavedSearch

from . import config
from .models import MemberCause

LINKS = {  # where each step is done: the URL names of docs/SITEMAP.md
    "profile": "profiles:me",
    "causes": "quests:causes",
    "saved_search": "nearme:find",
    "first_signup": "nearme:find",
    "first_checkin": "nearme:find",
}
CHECKIN_KEY = "first_checkin"
BUTTONS = {  # each step's own button, so four steps never share one label
    "causes": _("Choose causes"),
    "saved_search": _("Save a search"),
    "first_signup": _("Find a day"),
    "first_checkin": _("Open your next day"),
}


@dataclass(frozen=True)
class Step:
    key: str
    label: str  # English from data/quests.json; translated when shown
    text: str
    done: bool
    url: str
    button: str  # English; translated when shown


def _done(user):
    """Which steps are done, from one query."""
    me = OuterRef("pk")
    row = (
        get_user_model()
        .objects.filter(pk=user.pk)
        .annotate(
            has_causes=Exists(MemberCause.objects.filter(user=me)),
            has_search=Exists(SavedSearch.objects.filter(user=me)),
            has_signup=Exists(SignUp.objects.filter(user=me)),
            has_checkin=Exists(HourEntry.objects.filter(user=me, status="verified")),
            next_day=Subquery(
                SignUp.objects.filter(user=me, event__ends_at__gt=timezone.now())
                .order_by("event__starts_at")
                .values("event_id")[:1]
            ),
        )
        .values("has_causes", "has_search", "has_signup", "has_checkin", "next_day")
        .get()
    )
    return row["next_day"], {
        "profile": True,  # a member exists: the account and profile start at joining
        "causes": row["has_causes"],
        "saved_search": row["has_search"],
        "first_signup": row["has_signup"],
        "first_checkin": row["has_checkin"],
    }


def first_steps(user):
    """The five steps of data/quests.json, each done or not."""
    next_day, done = _done(user)
    return tuple(
        Step(
            item["key"],
            item["label"],
            item["text"]["label"],
            done.get(item["key"], False),
            _url(item["key"], next_day),
            BUTTONS.get(item["key"], "Do this step"),
        )
        for item in config.settings().first_steps
    )


def _url(key, next_day):
    """Where a step is done; the check-in step opens the member's next joined day, else Find."""
    if key == CHECKIN_KEY and next_day:
        return reverse("events:detail", args=[next_day])
    return reverse(LINKS[key])


def established(found):
    """True once the member has a verified hour of any kind: the first steps are for newcomers and then end."""
    return any(step.key == CHECKIN_KEY and step.done for step in found)
