"""Small response helpers of this slice (SO2): every private page of it is kept out of search results, and a form that says where to come back to is only believed when that is this site."""

from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme


def back(request, fallback):
    """Redirect to the posted `next` address when it stays on this site, else to `fallback`."""
    target = request.POST.get("next", "")
    allowed = url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return redirect(target if allowed else fallback)


def noindex(response):
    """A page about one member's own day, chat, follows or recap is never indexed."""
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
