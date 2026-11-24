"""Connections (PV1): mutual, by request and acceptance. A member may ask someone they volunteered beside (both opted in to People you may have met) or whose profile they can open; the other accepts or declines, and the asker is never told of a decline. Either may end it, and a silent block ends it too. Numbers: data/audience.json (DRAFT)."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.accounts import services as accounts
from apps.messaging.models import Block

from . import limits
from .models import ASKED, CONNECTED, DECLINED, ENDED, Connection, ConnectionList, ListEntry


class RuleError(ValueError):
    """The request was refused; the message may be shown to the member and never reveals a block or a decline."""


def _pair(a_id, b_id):
    return Q(asker_id=a_id, asked_id=b_id) | Q(asker_id=b_id, asked_id=a_id)


def between(a, b):
    """The row between two members, or None."""
    return Connection.objects.filter(_pair(a.pk, b.pk)).first()


def _off_lists(a_id, b_id):
    ListEntry.objects.filter(
        Q(connection_list__owner_id=a_id, person_id=b_id)
        | Q(connection_list__owner_id=b_id, person_id=a_id)
    ).delete()


def _set(row, state, **fields):
    row.state, row.changed_at = state, timezone.now()
    for name, value in fields.items():
        setattr(row, name, value)
    row.save()
    if state == ENDED:
        _off_lists(row.asker_id, row.asked_id)
    return row


def _knows(asker, other):
    """They had hours verified on the same volunteer day (both opted in, apps.social) or the asker may open the other's profile. Crews (SO1) add a third way."""
    from apps.profiles import services as profiles  # noqa: PLC0415  (profiles reads this app's rule)
    from apps.profiles.models import Profile  # noqa: PLC0415
    from apps.social import meet  # noqa: PLC0415

    if meet.have_met(asker, other):
        return True
    profile = Profile.objects.select_related("user").filter(user=other).first()
    return profile is not None and profiles.can_view(asker, profile)


def _asked_lately(asker):
    """Requests this member sent in the last 24 hours that are still unanswered as far as they know."""
    since = timezone.now() - timedelta(days=1)
    return Connection.objects.filter(
        asker=asker, state__in=(ASKED, DECLINED), changed_at__gte=since
    ).count()


def ask(asker, other):
    """`asker` asks `other` to connect; returns the row. A request the other sent first (even one the asker declined) becomes a connection. RuleError: oneself or a closed account, a member the asker blocked, someone they do not know, too many requests in a day, or asking again before the wait after an ending. When the other has blocked the asker the request is kept as declined: the asker sees it as sent, the other never sees it."""
    for attempt in range(2):
        try:
            with transaction.atomic():
                return _ask(asker, other)
        except IntegrityError:  # both asked at the same moment: the second reads the first's row
            if attempt:
                raise
    raise AssertionError("unreachable")


def _ask(asker, other):
    if other is None or other.pk == asker.pk or not (asker.is_active and other.is_active):
        raise RuleError(_("You cannot ask this member to connect."))
    if Block.objects.filter(blocker=asker, blocked=other).exists():
        raise RuleError(_("You blocked this member. Unblock them first."))
    silenced = Block.objects.filter(blocker=other, blocked=asker).exists()
    row = Connection.objects.select_for_update().filter(_pair(asker.pk, other.pk)).first()
    if row is not None and row.state != ENDED:
        if row.state == CONNECTED or row.asker_id == asker.pk or silenced:
            return row  # already connected, or already asked
        return _set(row, CONNECTED)  # the other asked first: now both want it
    wait = timedelta(days=limits.limits().ask_again_days)
    if row is not None and row.changed_at > timezone.now() - wait:
        raise RuleError(_("You cannot ask this member again yet."))
    if not _knows(asker, other):
        raise RuleError(
            _("You can ask people you volunteered beside, or whose profile you can open.")
        )
    if _asked_lately(asker) >= limits.limits().asks_per_day:
        raise RuleError(_("You reached today's limit of requests. Try again tomorrow."))
    state = DECLINED if silenced else ASKED
    if row is None:
        row = Connection.objects.create(asker=asker, asked=other, state=state)
    else:
        row = _set(row, state, asker=asker, asked=other)
    if state == ASKED:
        _tell(other)
    return row


def _tell(other):
    """A notice to the member asked, keyed by the UTC day: at most one a day, naming nobody. Never sent for a request kept as declined (a block), so the blocker never learns of it."""
    from apps.notify import services as notify  # noqa: PLC0415  (notify reads nothing of this app)
    from apps.notify.kinds import CONNECTION_ASKED  # noqa: PLC0415

    notify.send(other.pk, CONNECTION_ASKED, key=timezone.now().date().isoformat())


def _waiting(user, asker):
    return (
        Connection.objects.select_for_update().filter(asker=asker, asked=user, state=ASKED).first()
    )


@transaction.atomic
def accept(user, asker):
    """`user` accepts the request `asker` sent. False when there is none to accept."""
    row = _waiting(user, asker)
    if row is None or not asker.is_active:
        return False
    _set(row, CONNECTED)
    return True


@transaction.atomic
def decline(user, asker):
    """`user` declines the request; the asker is never told (to them it still reads as asked)."""
    row = _waiting(user, asker)
    if row is None:
        return False
    _set(row, DECLINED)
    return True


@transaction.atomic
def withdraw(user, asked):
    """`user` takes back a request they sent, declined or not; asking again waits (ask_again_days)."""
    row = (
        Connection.objects.select_for_update()
        .filter(asker=user, asked=asked, state__in=(ASKED, DECLINED))
        .first()
    )
    if row is None:
        return False
    _set(row, ENDED)
    return True


@transaction.atomic
def remove(user, other):
    """Either person ends a connection; each leaves the other's lists."""
    row = (
        Connection.objects.select_for_update()
        .filter(_pair(user.pk, other.pk), state=CONNECTED)
        .first()
    )
    if row is None:
        return False
    _set(row, ENDED)
    return True


@transaction.atomic
def end(a_id, b_id):
    """End whatever stands between two members (a silent block calls this); each leaves the other's lists."""
    Connection.objects.filter(_pair(a_id, b_id)).exclude(state=ENDED).update(
        state=ENDED, changed_at=timezone.now()
    )
    _off_lists(a_id, b_id)


def standing(viewer, other):
    """How `viewer` stands to `other`, for the button on a profile page: "connected"; "asked" when the viewer asked (a decline still reads so); "wants" when the other asked the viewer and waits; "" otherwise (nothing, ended, or a request the viewer declined)."""
    row = between(viewer, other)
    if row is None or row.state == ENDED:
        return ""
    if row.state == CONNECTED:
        return "connected"
    if row.asker_id == viewer.pk:
        return "asked"
    return "wants" if row.state == ASKED else ""


def connections_of(user):
    """The member's connections: active accounts that neither person has blocked, by name."""
    rows = Connection.objects.filter(Q(asker=user) | Q(asked=user), state=CONNECTED)
    ids = {a if b == user.pk else b for a, b in rows.values_list("asker_id", "asked_id")}
    blocks = Block.objects.filter(
        Q(blocker=user, blocked_id__in=ids) | Q(blocked=user, blocker_id__in=ids)
    ).values_list("blocker_id", "blocked_id")
    ids -= {a if b == user.pk else b for a, b in blocks}
    people = get_user_model().objects.filter(pk__in=ids, is_active=True)
    return list(people.order_by("display_name", "pk"))


def incoming(user):
    """Requests waiting for this member's answer, oldest first: never a declined one or one from a closed account."""
    rows = Connection.objects.filter(asked=user, state=ASKED, asker__is_active=True)
    return list(rows.select_related("asker").order_by("changed_at", "pk"))


def outgoing(user):
    """Requests this member sent that are open as far as they know: a declined one still reads as asked."""
    rows = Connection.objects.filter(asker=user, state__in=(ASKED, DECLINED))
    return list(rows.select_related("asked").order_by("changed_at", "pk"))


def _names(users):
    return sorted(person.display_name for person in users)


@accounts.exporter("connections")
def export(user):
    """Part of "Download my data": connections, requests sent and received, and the member's lists with who is on them, as names (never an email). None when there is nothing."""
    lists = ConnectionList.objects.filter(owner=user).prefetch_related("entries__person")
    data = {
        "connections": _names(connections_of(user)),
        "requests_sent": _names(row.asked for row in outgoing(user)),
        "requests_received": _names(row.asker for row in incoming(user)),
        "lists": [
            {"name": named.name, "people": _names(e.person for e in named.entries.all())}
            for named in lists
        ],
    }
    return data if any(data.values()) else None
