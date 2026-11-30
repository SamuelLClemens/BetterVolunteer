"""The switch's door for the benefit engine's pages (G4): while `enabled` in data/benefits.json is false every page answers 404 for everyone, a visitor included, as if it did not exist."""

from functools import wraps

from django.http import Http404

from . import config


def pooled(view):
    """Wrap a view: 404 before anything else while donating and the Community Pool are off (`pool_enabled`, which needs the engine on too)."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not config.pool_enabled():
            raise Http404
        return view(request, *args, **kwargs)

    return wrapper


def switched(view):
    """Wrap a view: 404 before anything else (sign-in included) while the benefit engine is off."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not config.enabled():
            raise Http404
        return view(request, *args, **kwargs)

    return wrapper


def vouchers(view):
    """Wrap a view: 404 before anything else (sign-in included) while the voucher pages are off (`vouchers_enabled`)."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not config.vouchers_enabled():
            raise Http404
        return view(request, *args, **kwargs)

    return wrapper
