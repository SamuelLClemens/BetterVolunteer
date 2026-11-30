"""Messages from businesses and invitations from nonprofits (TL1, DRAFT behind the two switches; legal items 147(c) and 148(b)). The rules of messaging hold: its switch, a proved email, the silent block (a blocked send is kept as not delivered and the sender sees nothing different) and our team's hiding of a sender. A business has a daily cap that counts every attempt; a member receives a weekly number of invitations at most. Text is never logged."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.messaging import hiding
from apps.messaging import services as messaging
from apps.messaging.models import Block
from apps.orgs.models import Organization

from . import choices, config, search
from .models import Contact, Openness, OrgDay


class Refused(ValueError):
    """The send itself is wrong (empty, too long, no role); the words are safe to show the sender."""


class TooMany(Exception):
    """A cap was reached: the business's day, or the member's week of invitations."""


class NotFound(LookupError):
    """No member this searcher may write to: unknown or old reference, flag off, closed, hidden, a minor, the other country or the searcher."""


def member_for(org, side, viewer, ref):
    """The member behind `ref` if this searcher may write to them now; NotFound otherwise."""
    row = Openness.objects.select_related("user").filter(ref=ref).first() if ref else None
    if row is None or not choices.is_open(row, side) or not config.enabled(side):
        raise NotFound
    user = row.user
    if not user.is_active or user.pk == viewer.pk or user.country != org.country:
        raise NotFound
    if not search.findable(user):
        raise NotFound
    return user


@transaction.atomic
def _count_day(org):
    """Count this attempt against the business's UTC day, in turn with its other sends."""
    Organization.objects.select_for_update(of=("self",)).get(pk=org.pk)
    row, _created = OrgDay.objects.get_or_create(org=org, day=timezone.now().date())
    if row.count >= config.number("employer_messages_per_day"):
        raise TooMany
    row.count += 1
    row.save(update_fields=["count"])


def _week_full(member):
    since = timezone.now() - timedelta(days=7)
    received = Contact.objects.filter(
        member=member, kind=Contact.INVITATION, delivered=True, created_at__gte=since
    )
    return received.count() >= config.number("invitations_per_week")


def _clean(body, role, side):
    try:
        body = messaging.clean(body)
    except messaging.Refused as problem:
        raise Refused(str(problem)) from problem
    role = (role or "").strip()[:120]
    if side == config.NONPROFIT and not role:
        raise Refused(_("Name the role you are inviting them to."))
    return body, role


def send(viewer, org, side, ref, body, role=""):
    """Send a message (a business) or an invitation (a nonprofit) to the member behind `ref`. Returns the Contact. A block or our team's hiding changes only `delivered`."""
    if not messaging.may_send(viewer):
        raise NotFound
    member = member_for(org, side, viewer, ref)
    body, role = _clean(body, role, side)
    kind = Contact.MESSAGE if side == config.EMPLOYER else Contact.INVITATION
    blocked = Block.objects.filter(blocker=member, blocked=viewer).exists()
    delivered = not blocked and not hiding.is_hidden(viewer)
    with transaction.atomic():
        if side == config.EMPLOYER:
            _count_day(org)
        else:
            get_user_model().objects.select_for_update(of=("self",)).get(pk=member.pk)
            if _week_full(member):
                raise TooMany
        return Contact.objects.create(
            kind=kind,
            org=org,
            org_name=org.name[:120],
            sender=viewer,
            member=member,
            role=role,
            body=body,
            delivered=delivered,
        )


def received(member):
    """What reached the member, newest first. A blocked or hidden send never shows."""
    return Contact.objects.filter(member=member, delivered=True)
