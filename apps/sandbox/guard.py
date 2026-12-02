"""The two independent guards: the sandbox setting (set only by the sandbox settings modules) and a host named in SANDBOX_HOSTS. A sandbox page answers 404 unless both hold; the seed command and Reset refuse unless the setting is on, every allowed host is a sandbox host and every account in the database is made up (an address at example.com), so a wrong database address can never flush real people."""

from functools import wraps

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import CommandError
from django.http import Http404


def setting_on():
    return bool(getattr(settings, "BV_SANDBOX", False))


def hosts():
    return {h.lower() for h in getattr(settings, "SANDBOX_HOSTS", [])}


def host_named(request):
    """True when the request's host is one of SANDBOX_HOSTS."""
    return request.get_host().split(":")[0].lower().strip("[]") in hosts()


def only_sandbox_hosts():
    """True when no other host is allowed to reach this deploy: the second guard of the seed command, which has no request."""
    allowed = {h.lower() for h in settings.ALLOWED_HOSTS if h and h != "testserver"}
    return bool(hosts()) and allowed <= hosts()


def sandbox_only(view):
    """Wrap a view: 404 unless the setting is on and the host is named."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not (setting_on() and host_named(request)):
            raise Http404
        return view(request, *args, **kwargs)

    return wrapper


def require_for_command():
    """Refuse to touch the database unless both guards hold."""
    if not setting_on():
        raise CommandError("Refused: this is not the sandbox (BV_SANDBOX is off).")
    if not only_sandbox_hosts():
        raise CommandError("Refused: a host that is not in SANDBOX_HOSTS may reach this site.")
    if real_people():
        raise CommandError(
            "Refused: this database holds an account outside example.com, so it is not the sandbox's."
        )


def real_people():
    """True when any account's address is not at example.com: the database is not made up (SB1b)."""
    return get_user_model().objects.exclude(email__iendswith="@example.com").exists()
