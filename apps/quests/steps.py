"""The first-steps quest (GM1): five onboarding steps, the first (profile) already done for every new member. It is a checklist that awards nothing (no stamp, no rhythm month, no level, no perk), so it never rewards a click; its last step reads a verified check-in only."""

from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef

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
    "first_checkin": "home:index",
}
CHECKIN_SOURCES = ("location", "qr")  # HourEntry.source of a check-in


@dataclass(frozen=True)
class Step:
    key: str
    label: str  # English from data/quests.json; translated when shown
    text: str
    done: bool
    url_name: str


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
            has_checkin=Exists(
                HourEntry.objects.filter(user=me, status="verified", source__in=CHECKIN_SOURCES)
            ),
        )
        .values("has_causes", "has_search", "has_signup", "has_checkin")
        .get()
    )
    return {
        "profile": True,  # a member exists: the account and profile start at joining
        "causes": row["has_causes"],
        "saved_search": row["has_search"],
        "first_signup": row["has_signup"],
        "first_checkin": row["has_checkin"],
    }


def first_steps(user):
    """The five steps of data/quests.json, each done or not."""
    done = _done(user)
    return tuple(
        Step(
            item["key"],
            item["label"],
            item["text"]["label"],
            done.get(item["key"], False),
            LINKS[item["key"]],
        )
        for item in config.settings().first_steps
    )
