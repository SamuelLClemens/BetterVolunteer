"""Changing how an account signs in (passkeys, authenticator app, recovery codes) needs a recent sign-in."""

from django.conf import settings
from django.utils.translation import gettext as _

from . import services

# allauth's management pages: the ones that add, remove, show or replace a way in. Signing in with them stays open.
GUARDED = {
    "mfa_activate_totp",
    "mfa_deactivate_totp",
    "mfa_view_recovery_codes",
    "mfa_download_recovery_codes",
    "mfa_generate_recovery_codes",
    "mfa_add_webauthn",
    "mfa_edit_webauthn",
    "mfa_remove_webauthn",
}


class RecentSignInMiddleware:
    """A stale session that opens one of `GUARDED` is ended; the person logs in again and comes back to the page."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        match = request.resolver_match
        if match is None or match.url_name not in GUARDED or not request.user.is_authenticated:
            return None
        if services.signed_in_recently(request, settings.SECURITY_CHANGE_SIGN_IN_SECONDS):
            return None
        from .views import log_in_again  # views import the models, which need the apps loaded

        return log_in_again(
            request,
            _("To protect your account, please log in again before changing how you sign in."),
        )
