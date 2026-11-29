"""Kudos (SO2): one tap from the fixed list to a person met on a day. Both must have been there (the giver has a recap of the day and the receiver is among the people met on it), nobody is blocked either way, and both are adults or both minors. Everything that could tell the giver something about a stranger (an unknown code, someone not met, a block, the other age class) answers with the same words. The receiver sees the kind and the day, never the giver."""

from django.db import IntegrityError, transaction
from django.utils.translation import gettext as _

from apps.orgs.services import RuleError

from . import access, config, people
from .models import Kudos, Recap


def _cannot():
    return RuleError(_("You cannot send kudos to this person for this day."))


def give(giver, event, code, kind):
    """Send kudos for `event` to the person with this code. Returns the kudos, or raises RuleError with words for the person."""
    if not access.may_kudos(giver):
        raise RuleError(_("Kudos are switched off."))
    if kind not in dict(config.kudos_kinds()):
        raise RuleError(_("Choose one kind of kudos from the list."))
    if not Recap.objects.filter(user=giver, event=event).exists():
        raise _cannot()
    card = next((one for one in people.met_on(giver, event) if one.code == code), None)
    if card is None:
        raise _cannot()
    try:
        with transaction.atomic():
            return Kudos.objects.create(giver=giver, receiver_id=card.pk, event=event, kind=kind)
    except IntegrityError:
        raise RuleError(_("You already sent kudos to this person for this day.")) from None


def received(user, event):
    """The kinds of kudos `user` received for a day, as words with a count when there are several (never who sent them)."""
    counts = {}
    for row in Kudos.objects.filter(receiver=user, event=event):
        counts[row.kind] = counts.get(row.kind, 0) + 1
    words = []
    for kind, number in counts.items():
        label = config.kudos_label(kind)
        if label:
            words.append(f"{label} ({number})" if number > 1 else label)
    return words


def sent_kinds(user, event):
    """{receiver id: kind} of the kudos `user` sent for a day."""
    return dict(Kudos.objects.filter(giver=user, event=event).values_list("receiver_id", "kind"))
