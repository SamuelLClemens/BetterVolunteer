"""Root URL map (with the branded 404 handler): the health check, /favicon.ico, the web app manifest, robots.txt, the sitemap, the country switch and the card-check short links sit outside language prefixes; every page lives under /<language>/ (a /c/<code> link without one is sent to the visitor's language); the admin signs in through the site's own sign-in."""

from allauth.account.decorators import secure_admin_login
from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.urls import include, path, re_path

from apps.accounts.urls import allauth_urlpatterns
from apps.core.app_views import service_worker, version
from apps.core.securitytxt import security_txt
from apps.core.views import favicon, health, manifest, market, robots, sitemap, sitemap_file
from apps.credentials import views as credentials
from apps.identity import views as identity
from apps.levels import printviews as levels_print
from apps.levels import views as levels

# Staff reach /<language>/admin/ only through the normal sign-in (emailed link or code, passkey, authenticator app, allauth's limits):
# an anonymous visitor is sent to Log in, a signed-in member who is not staff gets a 403, and the admin's own password form is gone.
# Must run before `admin.site.urls` is read below, because the admin URL list is built from `admin.site.login`.
admin.site.login = secure_admin_login(admin.site.login)

handler500 = "apps.core.views.server_error"  # a database that does not answer shows the paused page inside the shell (BV-MENU-FIX)
handler404 = "apps.core.views.not_found"  # the branded 404 page (apps/core/templates/404.html)

urlpatterns = [
    path("health", health, name="health"),
    path(
        "favicon.ico", favicon, name="favicon"
    ),  # the browser's default icon address: no language prefix
    path(
        "manifest.webmanifest", manifest, name="manifest"
    ),  # the saved home-screen name and icons: no language prefix
    path(
        "sw.js", service_worker, name="service_worker"
    ),  # the service worker: site root so its scope is the whole site
    path("version.json", version, name="version"),  # the release this server runs
    path("robots.txt", robots, name="robots"),  # what search engines may not read, and the sitemap
    path(
        ".well-known/security.txt", security_txt, name="security_txt"
    ),  # where to report a vulnerability (RFC 9116)
    path("sitemap.xml", sitemap, name="sitemap"),  # the public pages in the live languages
    re_path(
        r"^sitemap-(?P<family>pages|register)-(?P<number>[1-9][0-9]*)\.xml$",
        sitemap_file,
        name="sitemap_file",
    ),  # the numbered files the index names (L4b); a number has one address
    path(
        "market/", market, name="market"
    ),  # the country switch (POST only): sets the functional cookie
    path(
        "v/", levels.lookup, name="card_check"
    ),  # short links for a card check: no language prefix
    path("v/<str:token>", levels.verify, name="card_verify"),
    path(
        "p/<str:token>", levels_print.check, name="card_print_check"
    ),  # a printed card's QR (P1): no language prefix, shows the name only to a team member
    path(
        "credentials/c/<str:token>/", credentials.check, name="credentials_check"
    ),  # a credential's public address: no language prefix
    path("credentials/issuer/<str:code>/", credentials.issuer, name="credentials_issuer"),
    path(
        "identity/webhook/", identity.webhook, name="identity_webhook"
    ),  # the identity provider's signed call (ID1): no language prefix
    path("", include("apps.media.urls")),  # stored images: /images/<key>/, no language prefix
]
urlpatterns += i18n_patterns(
    path("admin/", admin.site.urls),
    path("accounts/", include(allauth_urlpatterns)),
    path("", include("apps.core.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.home.urls")),
    path("", include("apps.pages.urls")),
    path("", include("apps.events.urls")),
    path("", include("apps.orgs.urls")),
    path("", include("apps.hours.urls")),
    path("", include("apps.checkin.urls")),
    path("", include("apps.levels.urls")),
    path("", include("apps.profiles.urls")),
    path("", include("apps.professional.urls")),
    path("", include("apps.talent.urls")),
    path("", include("apps.audience.urls")),
    path("", include("apps.ratings.urls")),
    path("", include("apps.rewards.urls")),
    path("", include("apps.benefits.urls")),
    path("", include("apps.sponsors.urls")),
    path("", include("apps.social.urls")),
    path("", include("apps.notify.urls")),
    path("", include("apps.safety.urls")),
    path("", include("apps.waitlist.urls")),
    path("", include("apps.external.urls")),
    path("", include("apps.messaging.urls")),
    path("", include("apps.nearme.urls")),
    path("", include("apps.jobs.urls")),
    path("", include("apps.volunteers.urls")),
    path("", include("apps.responses.urls")),
    path("", include("apps.proposals.urls")),
    path("", include("apps.measures.urls")),
    path("", include("apps.quests.urls")),
    path("", include("apps.bizpage.urls")),
    path("", include("apps.giving.urls")),
    path("", include("apps.company.urls")),
    path("", include("apps.gethelp.urls")),
    path("", include("apps.crews.urls")),
    path("", include("apps.waivers.urls")),
    path("", include("apps.socials.urls")),
    path("", include("apps.belonging.urls")),
    path("", include("apps.credentials.urls")),
    path("", include("apps.memories.urls")),
    path("", include("apps.identity.urls")),
)
# The sandbox tools exist only when config/settings/sandbox.py is the settings module (slice SB1); production never builds these addresses.
if getattr(settings, "BV_SANDBOX", False):
    urlpatterns.insert(0, path("sandbox/", include("apps.sandbox.urls")))
