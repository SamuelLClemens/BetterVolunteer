"""Account pages: log in, join, settings, data export and delete (the sign-in flows themselves are django-allauth's)."""

from functools import wraps

from allauth.account.utils import get_next_redirect_url
from allauth.account.views import RequestLoginCodeView, SignupByPasskeyView, SignupView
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
from django.views.decorators.http import require_http_methods, require_safe

from . import services
from .forms import DeleteForm, DisplayNameForm
from .models import DOORS

DOOR_CODES = [code for code, _label in DOORS]


class LoginView(RequestLoginCodeView):
    """Log in: an email code (or a passkey button); `next` brings the person back to where they were."""

    template_name = "accounts/login.html"


class JoinMixin:
    """The door, the pilot note and the first page after joining; shared by the email and the passkey sign-up."""

    def door(self):
        door = self.request.POST.get("door") or self.request.GET.get("as")
        return door if door in DOOR_CODES else "member"

    def get_initial(self):
        return {**super().get_initial(), "door": self.door()}

    def get_context_data(self, **kwargs):
        ret = super().get_context_data(**kwargs)
        door = self.door()
        params = {
            "as": door,
            **({"next": ret["redirect_field_value"]} if ret.get("redirect_field_value") else {}),
        }
        ret.update(
            door=door,
            invite_only=settings.INVITE_ONLY,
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


@login_required
@require_http_methods(["GET", "POST"])
def account_settings(request):
    form = DisplayNameForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Your name was saved."))
        return redirect("accounts:settings")
    passkeys = request.user.authenticator_set.filter(type="webauthn").count()
    return render(request, "accounts/settings.html", {"form": form, "passkeys": passkeys})


@login_required
@require_safe
@never_cache
def export(request):
    response = JsonResponse(
        services.export_data(request.user), json_dumps_params={"indent": 2, "ensure_ascii": False}
    )
    response["Content-Disposition"] = 'attachment; filename="better-volunteer-data.json"'
    return response


def recent_sign_in_required(view):
    """An old sign-in is ended and the person logs in again (code or passkey), then returns to this page."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if services.signed_in_recently(request):
            return view(request, *args, **kwargs)
        logout(request)
        messages.info(
            request, _("To protect your account, please log in again before deleting it.")
        )
        return redirect(
            f"{reverse('accounts:login')}?{urlencode({'next': request.get_full_path()})}"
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
