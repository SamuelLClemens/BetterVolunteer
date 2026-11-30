"""What one member sees of the socials of a day (slice SO3), and the one rule behind it: a social shows only to a signed-in adult who is signed up for the day or checked in to it, only once the day's nonprofit accepted it, only before it starts, only while its business is still an approved partner, and never to a member who said "Not for me". Nobody else sees it anywhere: not on Find, the lists, the home page, the calm list or a nonprofit's page."""

from django.utils import timezone

from apps.checkin.models import CheckIn
from apps.events.models import SignUp

from . import access, config
from .models import Social

OUTCOMES = (
    "verified",
    "review",
)  # the check-out outcomes that make a recap (apps/belonging/recaps.py)


def was_there(user, event_id):
    """Signed up for the day, or checked in to it."""
    if SignUp.objects.filter(user=user, event_id=event_id).exists():
        return True
    return CheckIn.objects.filter(user=user, event_id=event_id, outcome__in=OUTCOMES).exists()


def _partner(social):
    from apps.rewards import pledges  # imported late: rewards builds on many apps

    pledge = pledges.current(social.org)
    return social.org.kind == "business" and social.org.is_approved and bool(pledge and pledge.live)


def _shown(user, social):
    if social.alcohol and not config.alcohol_enabled():
        return False
    if social.alcohol and access.is_minor(user):
        return False  # even once minors are allowed, never to a social with alcohol
    return _partner(social)


def for_event(user, event):
    """The socials of this day this member may see, each with the member's own answer in `mine` ("", "going" or "no" never listed)."""
    if not access.may_see(user):
        return []
    now = timezone.now()
    rows = list(
        Social.objects.filter(event=event, state="accepted", starts_at__gt=now)
        .select_related("org")
        .order_by("starts_at", "id")
    )
    if not rows or not was_there(user, event.pk):
        return []
    answers = dict(user.social_replies.filter(social__in=rows).values_list("social_id", "answer"))
    shown = []
    for social in rows:
        if answers.get(social.pk) == "no" or not _shown(user, social):
            continue
        social.mine = answers.get(social.pk, "")
        shown.append(social)
    return shown


def visible(user, pk):
    """One social the member may see (for a reply), else None: the page answers 404."""
    if not access.may_see(user):
        return None
    social = Social.objects.filter(pk=pk, state="accepted").select_related("org", "event").first()
    if social is None:
        return None
    if not (social.starts_at > timezone.now() and was_there(user, social.event_id)):
        return None
    mine = user.social_replies.filter(social=social).values_list("answer", flat=True).first()
    if mine == "no" or not _shown(user, social):
        return None
    social.mine = mine or ""
    return social
