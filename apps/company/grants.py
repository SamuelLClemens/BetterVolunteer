"""The volunteer grant pledge (slice BZ2; legal items 152 and 178): a business pledges an amount for each verified hour its counted colleagues work at a nonprofit of its own country. The site stores and shows the pledge and its total and never moves money: the business pays the nonprofit directly, outside the site. A change of rate starts a new row, so hours already worked keep the rate they were worked under."""

import re
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.bizpage.report import money
from apps.orgs import services as orgs
from apps.rewards.scan import CURRENCY

from . import config
from .models import Grant

AMOUNT = re.compile(
    r"^\d{1,6}(?:\.\d{1,2})?$"
)  # digits with up to two decimals: no sign, no exponent
MINOR_UNITS = 100


def may_pledge(user, business):
    return (
        business.kind == "business"
        and business.is_approved
        and orgs.may_edit(orgs.role_of(user, business))
    )


def current(business):
    """The live pledge, or None."""
    return Grant.objects.filter(business=business, ended_on__isnull=True).first()


def rate_text(grant):
    """What one verified hour is pledged, as people write it ($15, $7.50, ₪40)."""
    return money(Decimal(grant.per_hour) / MINOR_UNITS, grant.currency)


def pledge(user, business, text):
    """Pledge an amount for each verified hour, or change the live rate from today. Raises a RuleError with a sentence when a rule stops it."""
    if not may_pledge(user, business):
        raise orgs.RuleError(
            _("Only an owner or admin of an approved business can pledge a grant.")
        )
    currency = CURRENCY.get(business.country, "")
    if not currency:
        raise orgs.RuleError(_("Volunteer grants are not available for your country yet."))
    typed = (text or "").strip()
    if not AMOUNT.match(typed):
        raise orgs.RuleError(_("Type an amount for one hour, for example 15 or 7.50."))
    per_hour = int(Decimal(typed) * MINOR_UNITS)
    most = config.settings().grant_max_per_hour
    if not 1 <= per_hour <= most:
        raise orgs.RuleError(
            _("The amount for one hour must be more than nothing and at most %(most)s.")
            % {"most": money(Decimal(most) / MINOR_UNITS, currency)}
        )
    today = timezone.localdate()
    try:
        with transaction.atomic():
            live = (
                Grant.objects.select_for_update()
                .filter(business=business, ended_on__isnull=True)
                .first()
            )
            if live is not None and live.per_hour == per_hour:
                return live
            if live is not None and live.started_on >= today:
                live.per_hour, live.currency = per_hour, currency
                live.save(update_fields=["per_hour", "currency"])
                return live
            if live is not None:
                live.ended_on = today - timedelta(days=1)
                live.save(update_fields=["ended_on"])
            return Grant.objects.create(
                business=business, per_hour=per_hour, currency=currency, started_on=today
            )
    except IntegrityError as error:  # two requests at once: the first one stands
        raise orgs.RuleError(
            _("The pledge was changed at the same moment. Reload and look.")
        ) from error


def end(user, business):
    """End the live pledge: hours worked from tomorrow are not covered."""
    if not may_pledge(user, business):
        raise orgs.RuleError(_("Only an owner or admin of an approved business can end a pledge."))
    Grant.objects.filter(business=business, ended_on__isnull=True).update(
        ended_on=timezone.localdate()
    )
