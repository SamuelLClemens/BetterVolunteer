"""A member's answer to a social (slice SO3): "going", checked against the size limit inside one transaction, or "Not for me", which hides the social from that member for good. Only counts leave this module: `going_count` is what the business is shown, through the floor of 10."""

from django.db import transaction
from django.utils.translation import gettext as _

from apps.orgs.services import RuleError

from . import member
from .models import Reply, Social


def going_count(social):
    return Reply.objects.filter(social=social, answer="going").count()


def is_full(social):
    return going_count(social) >= social.capacity


@transaction.atomic
def answer(user, pk, choice):
    """Save "going" or "no". Raises RuleError when the social is not for this member, or is full."""
    if choice not in ("going", "no"):
        raise RuleError(_("Choose going or not for me."))
    locked = Social.objects.select_for_update().filter(pk=pk).first()
    social = member.visible(user, pk) if locked else None
    if social is None:
        raise RuleError(_("This social is not available."))
    if choice == "going" and social.mine != "going" and is_full(locked):
        raise RuleError(_("This social is full."))
    Reply.objects.update_or_create(social=locked, user=user, defaults={"answer": choice})
    return social
