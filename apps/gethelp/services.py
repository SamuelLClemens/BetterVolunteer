"""Who may list a nonprofit's services and what a listing must hold (slice NP3): only an owner or an admin of an approved nonprofit lists, changes or removes a service, at most `max_services` of them; every text is plain and within its limit, every key is on the lists of data/gethelp.json and a listing says how to reach the nonprofit; a row that staff copied from public sources becomes the nonprofit's own words once the nonprofit changes it. Nothing is checked or ranked here."""

import re
from urllib.parse import quote, urlsplit, urlunsplit

from django.db import IntegrityError, transaction
from django.utils.translation import gettext as _

from apps.orgs import services as orgs
from apps.orgs.enrich import clean

from . import config
from .models import HelpService

RuleError = orgs.RuleError
LIMITS = {"name": 80, "summary": 300, "eligibility": 300, "how_to_reach": 300}
HOST = re.compile(r"[a-z0-9.-]+")
SAFE_PATH = "/%:@!$&'()*+,;=-._~"  # characters a path or query keeps; anything else (a Hebrew word) is percent-encoded
SAFE_QUERY = SAFE_PATH + "?"


class Invalid(RuleError):
    """Some fields cannot be used: `errors` maps a field name (or "" for the whole form) to its sentence."""

    def __init__(self, errors):
        super().__init__(" ".join(errors.values()))
        self.errors = errors


def listable(org):
    """Services may be listed and shown for this organization now: the switch is on and it is an approved nonprofit."""
    return config.settings().services_enabled and org.kind == "nonprofit" and org.is_approved


def may_change(role):
    """The people who edit the nonprofit's public page also edit its services."""
    return orgs.may_edit(role)


def for_team(org):
    """Every row of the nonprofit, hidden ones too, in the order the team reads them."""
    return HelpService.objects.filter(org=org).order_by("need", "name")


def _text(data, field, errors, required=""):
    """One plain text of at most its limit: tags and entities removed, spaces collapsed; too long is refused, never cut."""
    raw = " ".join(str(data.get(field) or "").split())
    if len(raw) > LIMITS[field]:
        errors[field] = _("Use at most %(n)s characters.") % {"n": LIMITS[field]}
        return ""
    value = clean.text(raw, LIMITS[field])
    if required and not value:
        errors[field] = required
    return value


def _web(value):
    """The address of a web page, "" when none was given, or None when it cannot be one. A bare `example.org/help` becomes https; credentials, spaces and other schemes are refused; a non-ASCII path is percent-encoded."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    if re.search(r"\s", raw):
        return None
    if "://" not in raw:
        raw = "https://" + raw
    try:
        parts = urlsplit(raw)
        host = (parts.hostname or "").lower().rstrip(".")
        port = parts.port
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or parts.username or parts.password:
        return None
    if (
        "." not in host
        or not HOST.fullmatch(host)
        or len(host) > 100
        or host.replace(".", "").isdigit()
    ):
        return None
    url = urlunsplit(
        (
            parts.scheme,
            host + (f":{port}" if port else ""),
            quote(parts.path, safe=SAFE_PATH),
            quote(parts.query, safe=SAFE_QUERY),
            "",
        )
    )
    return url if len(url) <= 200 else None


def _marks(values, options, field, message, errors):
    """The keys of one list the person ticked, in the file's order; a key the list does not hold is refused."""
    wanted = {values} if isinstance(values, str) else set(values or ())
    known = {item.key for item in options}
    if wanted - known:
        errors[field] = message
        return []
    return [item.key for item in options if item.key in wanted]


def clean_fields(org, data):
    """The cleaned values of one listing, ready to save, or `Invalid` with a sentence for each field that cannot be used."""
    current = config.settings()
    errors = {}
    need = str(data.get("need") or "")
    if current.need(need) is None:
        errors["need"] = _("Choose what the service helps with.")
    fields = {
        "need": need,
        "name": _text(data, "name", errors, _("Give the service a name.")),
        "summary": _text(data, "summary", errors, _("Say what the service offers.")),
        "eligibility": _text(data, "eligibility", errors),
        "languages": _marks(
            data.get("languages"),
            current.languages,
            "languages",
            _("Choose languages from the list."),
            errors,
        ),
        "access": _marks(
            data.get("access"),
            current.access,
            "access",
            _("Choose accessibility marks from the list."),
            errors,
        ),
        "how_to_reach": _text(data, "how_to_reach", errors),
    }
    phone = str(data.get("phone") or "").strip()
    fields["phone"] = clean.phone(phone, org.country) if phone else ""
    if phone and not fields["phone"]:
        errors["phone"] = _("Write a full phone number, with the area code.")
    email = str(data.get("email") or "").strip()
    fields["email"] = clean.email(email) if email else ""
    if email and not fields["email"]:
        errors["email"] = _("Write an email address that a person reads.")
    site = _web(data.get("website"))
    fields["website"] = site or ""
    if site is None:
        errors["website"] = _(
            "Write the address of a web page, for example https://example.org/help"
        )
    ways = ("phone", "email", "website", "how_to_reach")
    if not any(fields[way] for way in ways) and not any(way in errors for way in ways):
        errors[""] = _(
            "Add at least one way to reach you: a phone number, an email address, a web page or a few words."
        )
    if errors:
        raise Invalid(errors)
    return fields


def _guard(org, role):
    if not config.settings().services_enabled or org.kind != "nonprofit":
        raise RuleError(_("Services cannot be listed on this page."))
    if not org.is_approved:
        raise RuleError(_("You can list services once your nonprofit is approved."))
    if not may_change(role):
        raise RuleError(_("Only an owner or an admin can change the services."))


def _unique(org, name, keep=None):
    taken = HelpService.objects.filter(org=org, name__iexact=name)
    if keep is not None:
        taken = taken.exclude(pk=keep)
    if taken.exists():
        raise Invalid({"name": _("You already list a service with this name.")})


def _save(row):
    try:
        with transaction.atomic():
            row.save()
    except (
        IntegrityError
    ) as error:  # two saves of one name at once: the table's constraint stops the second
        raise Invalid({"name": _("You already list a service with this name.")}) from error
    return row


def add(org, role, data):
    """List one more service in the nonprofit's own words."""
    _guard(org, role)
    fields = clean_fields(org, data)
    limit = config.settings().max_services
    if HelpService.objects.filter(org=org).count() >= limit:
        raise RuleError(
            _("You can list up to %(n)s services. Remove one to add another.") % {"n": limit}
        )
    _unique(org, fields["name"])
    return _save(HelpService(org=org, **fields))


def change(org, role, pk, data):
    """Change a service. A row staff copied from public sources becomes the nonprofit's own words."""
    _guard(org, role)
    row = HelpService.objects.filter(org=org, pk=pk).first()
    if row is None:
        raise RuleError(_("That service is not on your list."))
    fields = clean_fields(org, data)
    _unique(org, fields["name"], keep=row.pk)
    for field, value in fields.items():
        setattr(row, field, value)
    row.source, row.source_url = "nonprofit", ""
    return _save(row)


def remove(org, role, pk):
    """Take a service off the list for good."""
    _guard(org, role)
    if not HelpService.objects.filter(org=org, pk=pk).delete()[0]:
        raise RuleError(_("That service is not on your list."))
