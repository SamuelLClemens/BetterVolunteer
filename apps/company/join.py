"""Joining a business's volunteering team by work email (slice BZ2; legal item 174; opt-in only). The member types their work address, the site emails a link to it, and following the link while signed in to the same account creates the place. The address is never stored: the link carries the account, the business and the domain, signed, and it works for a day (`link_valid_hours`). The answer to a typed address never says whether a mailbox exists."""

import logging

from django.conf import settings as django_settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.notify.limits import base_url
from apps.orgs import services as orgs
from apps.waitlist import throttle

from . import config, domains, team
from .models import Employee

logger = logging.getLogger(__name__)
SALT = "company.join.v1"
DAY = 24 * 60 * 60


def refusal(user, business):
    """Why this member cannot ask to join this business now, in plain words, or None."""
    place = team.place_of(user)
    if place is not None and place.business_id != business.pk:
        return _("You are already on another business's volunteering team. Leave it first.")
    if not domains.checked(business):
        return _("This business has no work email domain that staff have checked yet.")
    return None


def compose(business, address, token):
    """One plain-text message to the work address."""
    link = base_url() + reverse("company:confirm", kwargs={"org": business.slug, "token": token})
    hours = config.settings().link_valid_hours
    text = render_to_string(
        "company/email/confirm.txt", {"business": business, "link": link, "hours": hours}
    ).strip()
    subject = django_settings.ACCOUNT_EMAIL_SUBJECT_PREFIX + _(
        "Confirm your work address for %(name)s's volunteering team"
    ) % {"name": business.name}
    return EmailMessage(subject, text, django_settings.DEFAULT_FROM_EMAIL, [address])


def ask(user, business, address):
    """Email a link to the typed work address when it ends in one of the business's checked domains. Raises a RuleError with a sentence for the person when it cannot."""
    why = refusal(user, business)
    if why:
        raise orgs.RuleError(why)
    typed = (address or "").strip().lower()
    try:
        validate_email(typed)
    except ValidationError as error:
        raise orgs.RuleError(
            _("Type your work email address, for example name@acme.com.")
        ) from error
    domain = domains.matching(business, typed.rsplit("@", 1)[1])
    if not domain:
        wanted = " ".join("@" + name for name in domains.checked(business))
        raise orgs.RuleError(
            _("Use your work address: it must end in one of %(domains)s.") % {"domains": wanted}
        )
    current = config.settings()
    allowed = throttle.hit("company-join-member", str(user.pk), current.join_tries_per_day, DAY)
    allowed = (
        throttle.hit("company-join-address", typed, current.address_tries_per_day, DAY) and allowed
    )
    if not allowed:
        raise orgs.RuleError(_("Too many links were asked for today. Try again tomorrow."))
    token = signing.dumps({"u": user.pk, "b": business.pk, "d": domain}, salt=SALT)
    try:
        compose(business, typed, token).send()
    except Exception as error:  # a mail failure must not leak the address into a log
        logger.error("company: the confirmation email was not sent (%s)", type(error).__name__)
        raise orgs.RuleError(
            _("The email could not be sent. Try again in a little while.")
        ) from error


def read(token, business, user):
    """The domain a valid link was made for. Raises a RuleError when the link is old, damaged, for another business or for another account."""
    try:
        data = signing.loads(token, salt=SALT, max_age=config.settings().link_valid_hours * 3600)
    except signing.BadSignature as error:  # also an expired one
        raise orgs.RuleError(
            _("This link has expired or is not valid. Ask for a new one.")
        ) from error
    if data.get("b") != business.pk:
        raise orgs.RuleError(_("This link has expired or is not valid. Ask for a new one."))
    if data.get("u") != user.pk:
        raise orgs.RuleError(
            _("This link was made for another account. Sign in to the account that asked for it.")
        )
    return data["d"]


def confirm(user, business, token):
    """Create the member's place on the team from a valid link (nothing counts yet: that is a separate choice)."""
    domain = read(token, business, user)
    if not business.work_domains.filter(domain=domain, checked=True).exists():
        raise orgs.RuleError(_("This business no longer accepts joins by that domain."))
    why = refusal(user, business)
    if why:
        raise orgs.RuleError(why)
    try:
        with transaction.atomic():
            place, _made = Employee.objects.get_or_create(
                member=user, defaults={"business": business}
            )
    except IntegrityError:  # two clicks at once: the first one stands
        place = Employee.objects.get(member=user)
    return place
