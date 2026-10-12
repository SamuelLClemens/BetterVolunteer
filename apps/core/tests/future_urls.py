"""Navigation test URL map: today's public pages plus stand-ins for pages that later slices build (docs/SITEMAP.md)."""

from django.conf.urls.i18n import i18n_patterns
from django.http import HttpResponse
from django.urls import include, path


def stand_in(request, **kwargs):
    return HttpResponse("stand-in")


def app(namespace, *routes):
    patterns = [path(route, stand_in, name=name) for route, name in routes]
    return path("", include((patterns, namespace)))


urlpatterns = i18n_patterns(
    path("", include("apps.pages.urls")),
    app("events", ("opportunities/", "list"), ("calendar/", "calendar")),
    app("accounts", ("login/", "login"), ("join/", "join")),
    app("home", ("home/", "index")),
    app(
        "orgs",
        ("o/new/", "new"),
        ("o/<slug:org>/manage/", "dashboard"),
        ("o/<slug:org>/manage/team/", "team"),
        ("o/<slug:org>/manage/page/", "edit"),
    ),
)
