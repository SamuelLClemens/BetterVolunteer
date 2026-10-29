"""The sign-in link page: a GET asks "sign in as this address?", a POST spends the link and signs in through allauth."""

from allauth.account.internal.flows.email_verification import verify_email_indirectly
from allauth.account.internal.flows.login import perform_login, record_authentication
from allauth.account.models import Login
from allauth.account.utils import get_next_redirect_url
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import links, pending


def _expired(request):
    response = render(request, "accounts/link_expired.html", status=410)
    response["X-Robots-Tag"] = "noindex"
    return response


@never_cache
@require_http_methods(["GET", "POST"])
def sign_in_link(request, token):
    """Mail programs and scanners open links to check them, so opening this page changes nothing; only the button signs in."""
    link = links.lookup(token)
    if link is None:
        return _expired(request)
    if request.method == "GET":
        response = render(
            request,
            "accounts/link_confirm.html",
            {"email": link.email, "token": token, "next": get_next_redirect_url(request)},
        )
        response["X-Robots-Tag"] = "noindex"
        return response
    link = links.spend(token)
    if link is None:
        return _expired(request)
    pending.clear(request)  # a code entry left half-finished in this browser is no longer needed
    record_authentication(request, link.user, method="link", email=link.email)
    verify_email_indirectly(request, link.user, link.email)
    login = Login(user=link.user, redirect_url=get_next_redirect_url(request), email=link.email)
    return perform_login(request, login)
