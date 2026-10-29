"""URLs for accounts, mounted under each language prefix: our pages (paths and names: docs/SITEMAP.md) and allauth's plumbing."""

from allauth.account import urls as allauth_account_urls
from django.urls import include, path
from django.views.generic import RedirectView

from . import linkviews, views

app_name = "accounts"
urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    path("join/", views.JoinView.as_view(), name="join"),
    path("settings/", views.account_settings, name="settings"),
    path("settings/export/", views.export, name="export"),
    path("settings/delete/", views.delete, name="delete"),
]


def _to(name):
    return RedirectView.as_view(pattern_name=name, query_string=True)


# django-allauth's own pages, kept under /accounts/ with the URL names it looks up. Its login, sign-up and
# code-request pages become redirects to ours; password and email management are not mounted (no passwords).
_KEPT = {
    "account_logout",
    "account_inactive",
    "account_confirm_login_code",
}
allauth_urlpatterns = [
    path("login/", _to("accounts:login"), name="account_login"),
    path("signup/", _to("accounts:join"), name="account_signup"),
    path("login/code/", _to("accounts:login"), name="account_request_login_code"),
    path("signup/passkey/", views.JoinByPasskeyView.as_view(), name="account_signup_by_passkey"),
    path("confirm-email/", views.EmailCodeView.as_view(), name="account_email_verification_sent"),
    path("code/cancel/", views.cancel_code, name="account_cancel_code"),
    path("link/<str:token>/", linkviews.sign_in_link, name="account_sign_in_link"),
    path("reauthenticate/", views.reauthenticate, name="account_reauthenticate"),
    *[p for p in allauth_account_urls.urlpatterns if getattr(p, "name", None) in _KEPT],
    path(
        "2fa/", _to("accounts:settings"), name="mfa_index"
    ),  # our settings page lists every way in
    path("2fa/", include("allauth.mfa.urls")),
]
