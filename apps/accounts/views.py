"""Account pages: log in, join, settings, data export and delete (the sign-in flows themselves are django-allauth's)."""

from functools import wraps

from allauth.account.stages import EmailVerificationStage, LoginStageController
from allauth.account.utils import get_next_redirect_url
from allauth.account.views import (
    ConfirmEmailVerificationCodeView,
    RequestLoginCodeView,
    SignupByPasskeyView,
    SignupView,
)
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.core import countries

from . import pending, services
from .forms import DeleteForm, DisplayNameForm
from .models import DOORS

DOOR_CODES = [code for code, _label in DOORS]


class PendingCodeMixin:
    """Log in and Join always show their form, never a code page.

    A half-finished code entry of the other door, or one older than `pending.GRACE_SECONDS`, is dropped; a
    young one of this door stays, and the page says so with a link back to its code page. Sending the form
    starts again, so it clears first.
    """

    entry = "login"  # "join" for the sign-up pages

    def dispatch(self, request, *args, **kwargs):
        self.waiting = None
        if request.user.is_anonymous:
            self.waiting = pending.settle(request, self.entry, start=request.method == "POST")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ret = super().get_context_data(**kwargs)
        urlname = {"join": "account_email_verification_sent", "login": "account_confirm_login_code"}
        ret["waiting_url"] = reverse(urlname[self.waiting]) if self.waiting else None
        return ret


class LoginView(PendingCodeMixin, RequestLoginCodeView):
    """Log in: an email code (or a passkey button); `next` brings the person back to where they were."""

    template_name = "accounts/login.html"


class JoinMixin(PendingCodeMixin):
    """The door, the pilot note and the first page after joining; shared by the email and the passkey sign-up."""

    entry = "join"

    def door(self):
        door = self.request.POST.get("door") or self.request.GET.get("as")
        return door if door in DOOR_CODES else "member"

    def get_initial(self):
        initial = {**super().get_initial(), "door": self.door()}
        invited = services.invited_email(self.request)  # L9: the one-click link carried the address
        return {**initial, "email": invited} if invited else initial

    def get_context_data(self, **kwargs):
        ret = super().get_context_data(**kwargs)
        door = self.door()
        params = {
            "as": door,
            **({"next": ret["redirect_field_value"]} if ret.get("redirect_field_value") else {}),
        }
        ret.update(
            door=door,
            invite_only=settings.INVITE_ONLY and not services.nonprofit_door_open(door),
            passkey_join_url=f"{reverse('account_signup_by_passkey')}?{urlencode(params)}",
            email_join_url=f"{reverse('accounts:join')}?{urlencode(params)}",
        )
        return ret

    def get_success_url(self):
        user = getattr(
            self, "user", None
        )  # set once the form was saved; absent for people already signed in
        if user is None:
            return get_next_redirect_url(self.request) or services.start_url(self.request.user)
        return get_next_redirect_url(self.request) or services.after_join_url(user)


class JoinView(JoinMixin, SignupView):
    """Join: email, 18+ confirmation and the door they came through (`?as=member|nonprofit|business`)."""

    template_name = "accounts/join.html"


class JoinByPasskeyView(JoinMixin, SignupByPasskeyView):
    """The same sign-up, finished with a passkey instead of an emailed code."""

    template_name = "accounts/join_passkey.html"


class EmailCodeView(ConfirmEmailVerificationCodeView):
    """The code page after Join: with nothing waiting (a stale tab, Back after Cancel) it goes to Log in."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            pending.clear(request)
            return redirect("accounts:login")
        if LoginStageController.enter(request, EmailVerificationStage.key) is None:
            pending.clear_emailed_code(
                request
            )  # a leftover must not open a page that cannot finish
            return redirect("accounts:login")
        return super().dispatch(request, *args, **kwargs)


@require_POST
@never_cache
def cancel_code(request):
    """Cancel on a code page: forget the half-finished sign-in and show Log in (a safe `next` is kept)."""
    pending.clear(request)
    url = reverse("accounts:login")
    next_url = get_next_redirect_url(request)
    return redirect(f"{url}?{urlencode({'next': next_url})}" if next_url else url)


@require_http_methods(["GET", "POST"])
def account_settings(request):
    """Settings. A visitor gets a short page (Log in, then the country map as its last block, BV-CTRY1); a signed-in person gets their account settings with the same map last."""
    country_map = countries.settings_map(request)
    if not request.user.is_authenticated:
        if request.method == "POST":
            return redirect(f"{reverse('accounts:login')}?{urlencode({'next': request.path})}")
        return render(request, "accounts/settings_visitor.html", {"country_map": country_map})
    form = DisplayNameForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Your name was saved."))
        return redirect("accounts:settings")
    methods = request.user.authenticator_set
    context = {
        "form": form,
        "passkeys": methods.filter(type="webauthn").count(),
        "authenticator_app": methods.filter(type="totp").exists(),
        "country_map": country_map,
    }
    return render(request, "accounts/settings.html", context)


@login_required
@require_safe
@never_cache
def export(request):
    response = JsonResponse(
        services.export_data(request.user), json_dumps_params={"indent": 2, "ensure_ascii": False}
    )
    response["Content-Disposition"] = 'attachment; filename="better-volunteer-data.json"'
    return response


def log_in_again(request, text, next_url=None):
    """End the session and send the person to Log in with `text`; they return to `next_url` (this page) afterwards."""
    logout(request)
    messages.info(request, text)
    target = next_url or request.get_full_path()
    return redirect(f"{reverse('accounts:login')}?{urlencode({'next': target})}")


def reauthenticate(request):
    """allauth sends an old sign-in here to retype a password; nobody here uses one, so they log in again and return."""
    return log_in_again(
        request,
        _("To protect your account, please log in again before changing how you sign in."),
        get_next_redirect_url(request) or reverse("accounts:settings"),
    )


def recent_sign_in_required(view):
    """An old sign-in is ended and the person logs in again (link, code or passkey), then returns to this page."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if services.signed_in_recently(request):
            return view(request, *args, **kwargs)
        return log_in_again(
            request, _("To protect your account, please log in again before deleting it.")
        )

    return wrapper


@login_required
@recent_sign_in_required
@require_http_methods(["GET", "POST"])
def delete(request):
    form = DeleteForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        services.delete_account(request)
        messages.success(request, _("Your account and its data were deleted."))
        return redirect("pages:home")
    return render(request, "accounts/delete.html", {"form": form})
