"""The rules of messaging (slice M2): who may send, the daily cap, the silent block, reports, drafts and the queue for unclaimed nonprofits. Views only call these. Message text is never logged."""

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.profiles import services as profiles
from apps.safety import hide, restrictions

from . import config, hiding, notices
from .models import Block, Draft, Message, MessageReport, QueuedMessage, SendDay


class Refused(ValueError):
    """The send itself is wrong (empty, too long, no reason); the words are safe to show the sender."""


class TooMany(Exception):
    """The member has made the most sends we take in one UTC day."""


class NotFound(LookupError):
    """No such recipient for this sender in this market (missing, inactive, themselves, hidden or the other country)."""


def verified(user):
    """True for a signed-in member whose email address was proved (the emailed code does this)."""
    return (
        user.is_authenticated
        and EmailAddress.objects.filter(user=user, email__iexact=user.email, verified=True).exists()
    )


def may_send(user):
    return config.enabled() and verified(user)


def clean(body):
    body = (body or "").replace("\r\n", "\n").strip()
    if not body:
        raise Refused(_("Write a message first."))
    if len(body) > config.settings().max_length:
        raise Refused(_("That message is too long."))
    return body


# --- Drafts: what a person typed is kept until it is sent ---------------------------------


def member_target(handle):
    return f"u:{handle.lower()}"


def org_target(country, identifier):
    return f"r:{country}:{identifier}"[:80]


def save_draft(user, target, body):
    """Keep the words (cut to the column, never refused). An empty text removes nothing; sending does."""
    body = (body or "").strip()[: config.BODY_COLUMN]
    if body:
        Draft.objects.update_or_create(author=user, target=target, defaults={"body": body})


def draft_for(user, target):
    row = Draft.objects.filter(author=user, target=target).first()
    return row.body if row else ""


def _discard(user, target):
    Draft.objects.filter(author=user, target=target).delete()


# --- The daily cap ------------------------------------------------------------------------


@transaction.atomic
def _count(user):
    """Count this attempt against the member's day, in turn with their other sends."""
    get_user_model().objects.select_for_update().get(pk=user.pk)
    row, _created = SendDay.objects.get_or_create(user=user, day=timezone.now().date())
    if row.count >= config.settings().messages_per_day:
        raise TooMany
    row.count += 1
    row.save(update_fields=["count"])


# --- Sending ------------------------------------------------------------------------------


def recipient_for(sender, handle, market):
    """The member with this profile handle, if `sender` may write to them in `market`; else NotFound. A member whose country is known and is not the market is never found, and nor is one whose profile the sender may not open (the one rule of PV1; the owner's decision of 2026-11-24), so a handle kept from a time the profile was public opens nothing."""
    profile = profiles.find(handle) if isinstance(handle, str) else None
    if profile is None or hide.is_hidden(profile):
        raise NotFound
    user = profile.user
    if not user.is_active or user.pk == sender.pk or (user.country and user.country != market):
        raise NotFound
    if not profiles.can_view(sender, profile):
        raise NotFound
    return user


def send(sender, handle, body, market):
    """Send `body` to the member with `handle`. Returns the Message. Whether the recipient had blocked the sender, or staff hid the sender's sending, changes only `delivered`: the return value, the time taken and what the sender sees are the same. On any refusal the words are kept as a draft."""
    target = member_target(handle)
    try:
        if not may_send(sender):
            raise NotFound
        recipient = recipient_for(sender, handle, market)
        body = clean(body)
        _count(sender)
    except (Refused, TooMany):
        save_draft(sender, target, body)
        raise
    blocked = Block.objects.filter(blocker=recipient, blocked=sender).exists()
    delivered = not blocked and not hiding.is_hidden(sender) and not restrictions.is_limited(sender)
    message = Message.objects.create(
        sender=sender, recipient=recipient, market=market, body=body, delivered=delivered
    )
    _discard(sender, target)
    if delivered:
        notices.tell_new_message(recipient)  # MS1: at most one email a day, through apps/notify
    return message


def queue_for_nonprofit(sender, country, identifier, name, body, market):
    """Hold a message for a nonprofit nobody has claimed. Only the sender's own market's register (never the other country). The invitation email is a later slice."""
    target = org_target(country, identifier)
    try:
        if not may_send(sender) or country != market:
            raise NotFound
        body = clean(body)
        _count(sender)
    except (Refused, TooMany):
        save_draft(sender, target, body)
        raise
    row = QueuedMessage.objects.create(
        sender=sender, country=country, identifier=identifier, org_name=name[:200], body=body
    )
    _discard(sender, target)
    return row


# --- Reading ------------------------------------------------------------------------------


def inbox(user, market):
    return Message.objects.filter(recipient=user, delivered=True, market=market).select_related(
        "sender"
    )


def sent(user, market):
    """Every send, blocked or not: the sender cannot tell the difference."""
    return Message.objects.filter(sender=user, market=market).select_related("recipient")


def unread_count(user, market):
    return inbox(user, market).filter(read_at__isnull=True).count()


THREAD_LIMIT = 100


def thread(user, other, market):
    """The conversation between `user` and `other` in `market`, oldest to newest, the newest THREAD_LIMIT of it. The one function the conversation page reads through, so a later slice can swap the source. What `user` sent shows always (a send the other's block kept from them looks like any other); what `other` sent shows only when delivered, so a block of `other` by `user` hides their words."""
    rows = (
        Message.objects.filter(market=market)
        .filter(Q(sender=user, recipient=other) | Q(sender=other, recipient=user, delivered=True))
        .order_by("-created_at", "-id")[:THREAD_LIMIT]
    )
    return list(reversed(rows))


def mark_thread_read(user, other, market):
    """The recipient has now seen what `other` sent them in this conversation."""
    Message.objects.filter(
        sender=other, recipient=user, delivered=True, market=market, read_at__isnull=True
    ).update(read_at=timezone.now())


def has_blocked(user, other):
    return Block.objects.filter(blocker=user, blocked=other).exists()


def open_message(user, pk):
    """The message if `user` is its recipient (delivered) or its sender; marks it read for the recipient. NotFound otherwise."""
    message = Message.objects.select_related("sender", "recipient").filter(pk=pk).first()
    if message is None:
        raise NotFound
    if message.recipient_id == user.pk and message.delivered:
        if message.read_at is None:
            message.read_at = timezone.now()
            message.save(update_fields=["read_at"])
        return message
    if message.sender_id == user.pk:
        return message
    raise NotFound


# --- Report and block (the recipient's tools) ---------------------------------------------


def _received(user, pk):
    message = Message.objects.filter(pk=pk, recipient=user, delivered=True).first()
    if message is None:
        raise NotFound
    return message


def report(user, pk, reason):
    """Report a message you received. Returns True when a new report was recorded; a repeat returns False."""
    if reason not in config.settings().reasons:
        raise Refused(_("Choose a reason."))
    message = _received(user, pk)
    try:
        with transaction.atomic():
            MessageReport.objects.create(reporter=user, message=message, reason=reason)
    except IntegrityError:
        return False
    return True


def block_sender(user, pk):
    """Silently block the sender of a message you received: from now on their sends are kept but never reach you. They are told nothing."""
    message = _received(user, pk)
    if message.sender_id is None or message.sender_id == user.pk:
        return False
    _row, created = Block.objects.get_or_create(blocker=user, blocked=message.sender)
    return created


def block_member(user, handle, market):
    """Block the member behind a public profile you can open and may write to (the same rule as sending): their sends are kept but never reach you, and they are told nothing. Raises NotFound otherwise."""
    other = recipient_for(user, handle, market)
    _row, created = Block.objects.get_or_create(blocker=user, blocked=other)
    return created


def blocked_list(user):
    return Block.objects.filter(blocker=user).select_related("blocked").order_by("-created_at")


def unblock(user, pk):
    Block.objects.filter(blocker=user, pk=pk).delete()
