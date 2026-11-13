"""Saved searches (FD1): the opportunity filters a signed-in member wants to hear about. Rules only; a search belongs to its member and to one country, and is stopped by its token (the link in every digest email) or by the member."""

from django.db import transaction
from django.utils import timezone
from django.utils.http import urlencode
from django.utils.translation import gettext as _

from apps.accounts import services as accounts
from apps.nearme.models import SavedSearch
from apps.orgs.services import RuleError

from . import config


def enabled():
    return config.settings().saved_enabled


def mine(user, market):
    """The member's saved searches in this market (a member's other country's searches are not listed here)."""
    return SavedSearch.objects.filter(user=user, country=market)


@transaction.atomic
def save(user, market, find, cadence):
    """Save the filters of `find` for the member. The same filters twice switch the old search back on and change its cadence."""
    if not enabled():
        raise RuleError(_("Saved searches are not available yet."))
    if not user.is_authenticated:
        raise RuleError(_("Log in to save a search."))
    if cadence not in dict(SavedSearch.CADENCES):
        cadence = "weekly"
    query = find.canonical()
    saved = SavedSearch.objects.filter(user=user, country=market, query=query).first()
    if saved is None:
        if SavedSearch.objects.filter(user=user).count() >= config.settings().saved_per_member:
            raise RuleError(
                _("You can keep %(most)d saved searches. Remove one to save another.")
                % {"most": config.settings().saved_per_member}
            )
        return SavedSearch.objects.create(user=user, country=market, query=query, cadence=cadence)
    saved.cadence = cadence
    if saved.stopped_at:  # switched back on: only opportunities posted from now on are new
        saved.stopped_at, saved.last_checked_at = None, timezone.now()
    saved.save(update_fields=["cadence", "stopped_at", "last_checked_at"])
    return saved


def by_token(token):
    return SavedSearch.objects.filter(token=token).first()


def stop(saved):
    if saved.stopped_at is None:
        saved.stopped_at = timezone.now()
        saved.save(update_fields=["stopped_at"])


def address(saved):
    """The Find page of this saved search."""
    return "?" + urlencode({"tab": "opportunities"}) + ("&" + saved.query if saved.query else "")


def change(saved, action, cadence):
    """The member's own choices on one search: switch it off or on, daily or weekly, or remove it."""
    if action == "remove":
        saved.delete()
    elif action == "off":
        stop(saved)
    elif action == "on":
        saved.stopped_at, saved.last_checked_at = None, timezone.now()
        saved.save(update_fields=["stopped_at", "last_checked_at"])
    elif action == "cadence" and cadence in dict(saved.CADENCES):
        saved.cadence = cadence
        saved.save(update_fields=["cadence"])


@accounts.exporter("saved_searches")
def export(user):
    """Part of "Download my data": every saved search (its filters, rhythm and whether it is on)."""
    return [
        {
            "country": row.country,
            "filters": row.query,
            "cadence": row.cadence,
            "created": row.created_at.isoformat(),
            "last_sent": row.last_sent_at.isoformat() if row.last_sent_at else None,
            "stopped": row.stopped_at.isoformat() if row.stopped_at else None,
        }
        for row in SavedSearch.objects.filter(user=user)
    ]
