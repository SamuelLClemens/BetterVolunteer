"""The day chat (SO2): the people signed up for a day talk around the day only. Posting opens `chat_opens_hours_before` hours before the day starts and stops when the day ends (owner, 2026-11-29); the chat stays readable for `chat_read_only_hours_after` hours after the end and then closes, and its messages are deleted `chat_keep_days` days later. Only a member who is signed up takes part (anyone else, and a minor while minors are off, meets a 404). A member never reads the messages of someone they blocked, of a member whose sending staff hid, or of the other age class; staff can hide a message. Every rule is tested against the clock the caller passes."""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.events.models import SignUp
from apps.messaging import hiding
from apps.messaging.models import Block
from apps.orgs.services import RuleError

from . import access, config
from .models import ChatMessage, ChatReport

EARLY, OPEN, READ_ONLY, CLOSED = "early", "open", "read_only", "closed"
ADDRESS = re.compile(
    r"https?:|www\.|://|\b[a-z0-9-]+\.(?:com|org|net|io|co|me|ly|us|il|info|biz)\b", re.IGNORECASE
)


@dataclass(frozen=True)
class Window:
    """Where a day's chat stands: before it opens, open for posting, readable only, or closed."""

    state: str
    opens_at: datetime
    posting_ends_at: datetime
    closes_at: datetime


def window(event, now=None):
    """The state of the day's chat at `now`: early until `opens_at` (48 hours before the start), open until the day ends, read only until `closes_at` (72 hours after the end), then closed."""
    now = now or timezone.now()
    opens = event.starts_at - timedelta(hours=config.opens_hours_before())
    closes = event.ends_at + timedelta(hours=config.read_only_hours_after())
    if now < opens:
        state = EARLY
    elif now < event.ends_at:
        state = OPEN
    elif now < closes:
        state = READ_ONLY
    else:
        state = CLOSED
    return Window(state, opens, event.ends_at, closes)


def offered(event):
    """A day that has a chat at all: a published day of an approved nonprofit that is not ongoing."""
    return bool(event.org.is_approved and not event.is_cancelled and not event.ongoing)


def state_for(user, event, now=None):
    """The window if this member may enter this day's chat (switch on, not a minor, signed up for the day), else None."""
    if not access.may_chat(user) or not offered(event):
        return None
    if not SignUp.objects.filter(user=user, event=event).exists():
        return None
    return window(event, now)


def _own_or_shown(row, viewer, blocked, muted, classes):
    if row.author_id == viewer.pk:
        return True
    if row.hidden_at is not None or row.author_id in blocked or row.author_id in muted:
        return False
    if row.author_id not in classes:
        classes[row.author_id] = access.same_class(viewer, row.author)
    return classes[row.author_id]


def visible(viewer, event):
    """The newest messages the viewer may read, oldest first: their own, and everyone else's except what staff hid, what a blocked member wrote, what a member staff hid from everyone wrote, and what the other age class wrote."""
    blocked = set(Block.objects.filter(blocker=viewer).values_list("blocked_id", flat=True))
    muted = set(hiding.hidden_ids())
    classes = {}
    rows = ChatMessage.objects.filter(event=event).select_related("author")
    shown = []
    for row in rows.order_by("-created_at", "-id"):
        if _own_or_shown(row, viewer, blocked, muted, classes):
            shown.append(row)
            if len(shown) >= config.show_last():
                break
    shown.reverse()
    return shown


def _require(user, event, now, writing):
    win = state_for(user, event, now)
    if win is None:
        raise RuleError(_("This chat is not available to you."))
    if win.state == EARLY:
        raise RuleError(_("The chat has not opened yet."))
    if win.state == CLOSED:
        raise RuleError(_("This chat has closed."))
    if writing and win.state != OPEN:
        raise RuleError(_("The day has ended, so the chat is read only."))
    return win


def post(user, event, text, now=None):
    """Write a message while the chat is open. One line of plain words, no web address, at most `chat_max_per_hour` an hour."""
    now = now or timezone.now()
    _require(user, event, now, writing=True)
    body = " ".join((text or "").split())
    if not body:
        raise RuleError(_("Write a message first."))
    if len(body) > config.message_max():
        raise RuleError(
            _("A message has at most %(count)d characters.") % {"count": config.message_max()}
        )
    if not config.links_allowed() and ADDRESS.search(body):
        raise RuleError(_("Links cannot be posted here. Ask the nonprofit to share them."))
    recent = ChatMessage.objects.filter(
        event=event, author=user, created_at__gte=now - timedelta(hours=1)
    ).count()
    if recent >= config.max_per_hour():
        raise RuleError(_("You have written a lot in the last hour. Try again in a while."))
    return ChatMessage.objects.create(event=event, author=user, body=body)


def _shown_message(user, event, pk, now):
    _require(user, event, now, writing=False)
    message = next((row for row in visible(user, event) if row.pk == pk), None)
    if message is None or message.author_id == user.pk:
        raise RuleError(_("You cannot do this for that message."))
    return message


def report(user, event, pk, reason, now=None):
    """Report another member's message. A repeat changes nothing; the person gets the same thanks either way."""
    now = now or timezone.now()
    if reason not in dict(config.reasons()):
        raise RuleError(_("Choose a reason."))
    message = _shown_message(user, event, pk, now)
    try:
        with transaction.atomic():
            ChatReport.objects.create(reporter=user, message=message, reason=reason)
    except IntegrityError:
        return False
    return True


def block(user, event, pk, now=None):
    """Silently block the author of a message: their messages stop reaching you and they are told nothing. A block also ends a connection (apps.audience)."""
    message = _shown_message(user, event, pk, now or timezone.now())
    _row, created = Block.objects.get_or_create(blocker=user, blocked=message.author)
    return created


def purge(now=None):
    """Delete the messages of chats that closed more than `chat_keep_days` days ago. A message with an open report stays until staff settle it. Returns how many were deleted."""
    now = now or timezone.now()
    cutoff = now - timedelta(hours=config.read_only_hours_after(), days=config.keep_days())
    open_report = ChatReport.objects.filter(message=OuterRef("pk"), settled_at__isnull=True)
    old = ChatMessage.objects.filter(event__ends_at__lt=cutoff).exclude(Exists(open_report))
    count = old.count()
    old.delete()
    return count
