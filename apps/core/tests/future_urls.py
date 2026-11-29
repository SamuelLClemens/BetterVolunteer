"""Navigation test URL map: today's pages plus stand-ins for pages that later slices build (docs/SITEMAP.md)."""

from django.conf.urls.i18n import i18n_patterns
from django.http import HttpResponse
from django.urls import include, path

from apps.accounts.urls import allauth_urlpatterns
from apps.core.views import manifest


def stand_in(request, **kwargs):
    return HttpResponse("stand-in")


def app(namespace, *routes):
    patterns = [path(route, stand_in, name=name) for route, name in routes]
    return path("", include((patterns, namespace)))


# The page head links the manifest, so every URL map that renders a page needs it.
urlpatterns = [path("manifest.webmanifest", manifest, name="manifest")]
urlpatterns += i18n_patterns(
    path("accounts/", include(allauth_urlpatterns)),
    path("", include("apps.accounts.urls")),
    path("", include("apps.home.urls")),
    path("", include("apps.pages.urls")),
    app("events", ("opportunities/", "list"), ("calendar/", "calendar")),
    app("measures", ("impact/", "impact")),  # DN1: the footer links the Impact page
    app("nearme", ("find/", "find")),  # FD1: Explore leads to the Find page
    app(
        "orgs",
        ("o/new/", "new"),
        ("o/<slug:org>/manage/", "dashboard"),
        ("o/<slug:org>/manage/team/", "team"),
        ("o/<slug:org>/manage/page/", "edit"),
    ),
)
