"""Work email domains (slice BZ2; legal item 174): a business's team claims the domain its colleagues' work addresses end in, and staff check each claim in the admin before anyone can join by it. A public email provider can never be claimed (`refused_domains` in data/company.json). A claim holds only the domain: no address is kept."""

import re

from django.db import IntegrityError, transaction
from django.utils.translation import gettext as _

from apps.orgs import services as orgs

from . import config
from .models import WorkDomain

LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
TLD = re.compile(r"^(?:[a-z]{2,63}|xn--[a-z0-9-]{1,59})$")
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*://")


def normalize(text):
    """The bare lower-case domain in what a person typed (a web address and an email address are both fine), or "" when it cannot be a domain."""
    value = SCHEME.sub("", (text or "").strip().lower())
    value = value.rsplit("@", 1)[-1]
    value = value.split("/")[0].split("?")[0].split("#")[0].split(":")[0]
    value = value.removeprefix("www.").strip(".")
    labels = value.split(".")
    if len(value) > 253 or len(labels) < 2:
        return ""
    if not all(LABEL.match(label) for label in labels) or not TLD.match(labels[-1]):
        return ""
    return value


def may_claim(user, business):
    """Owners and admins of an approved business."""
    return (
        business.kind == "business"
        and business.is_approved
        and orgs.may_edit(orgs.role_of(user, business))
    )


def claim(user, business, text):
    """Claim a domain: it waits for staff to check it before colleagues can join by it."""
    if not may_claim(user, business):
        raise orgs.RuleError(
            _("Only an owner or admin of an approved business can claim a domain.")
        )
    current = config.settings()
    domain = normalize(text)
    if not domain:
        raise orgs.RuleError(_("Type your company's domain, for example acme.com."))
    if domain in current.refused_domains:
        raise orgs.RuleError(
            _(
                "That is an email provider or a shared name, not one company's domain. Type your company's own domain."
            )
        )
    if business.work_domains.count() >= current.max_domains:
        raise orgs.RuleError(
            _("A business may claim at most %(count)d domains. Remove one first.")
            % {"count": current.max_domains}
        )
    try:
        with transaction.atomic():
            return WorkDomain.objects.create(business=business, domain=domain)
    except IntegrityError as error:
        raise orgs.RuleError(_("That domain is already claimed by a business.")) from error


def release(user, business, pk):
    """Give a claim up (colleagues who already joined stay on the team)."""
    if not may_claim(user, business):
        raise orgs.RuleError(
            _("Only an owner or admin of an approved business can remove a domain.")
        )
    WorkDomain.objects.filter(pk=pk, business=business).delete()


def checked(business):
    """The business's domains that staff checked, as plain text."""
    return list(business.work_domains.filter(checked=True).values_list("domain", flat=True))


def matching(business, host):
    """The checked domain of the business that `host` (what follows the @ of an address) is or sits under, or ""."""
    host = (host or "").strip().lower().strip(".")
    for domain in checked(business):
        if host == domain or host.endswith("." + domain):
            return domain
    return ""
