"""Manage pages: sign in, then membership, then `request.org` so the navigation follows the organization."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.views.decorators.cache import never_cache

from . import services


def manage(view):
    """Wrap a view `(request, org, mine)`: only members reach it, and `request.org` is set (docs/SITEMAP.md)."""

    @login_required
    @never_cache
    @wraps(view)
    def wrapper(request, org, *args, **kwargs):
        mine = services.membership_by_slug(request.user, org)
        if mine is None:
            raise Http404  # other people's organizations look like they do not exist
        request.org, request.membership = mine.org, mine
        return view(request, mine.org, mine, *args, **kwargs)

    return wrapper
