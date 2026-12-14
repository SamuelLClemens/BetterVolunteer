"""Track colour themes (TR1): every URL name has exactly one track, every page carries its track as data-track on <body> (visitors and members are volunteers, an organisation's pages wear its kind), tokens.css turns each track into its colours and the parts a track recolours read the tokens it sets. The contrast of the colours is measured in test_tokens.py and test_legacy_colours.py."""

import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory
from django.urls import URLResolver, get_resolver, reverse

from apps.core import colour, nav
from apps.core.context import shell
from apps.core.nav import PAGE_TRACK, TRACKS, track_of

ROOT = Path(__file__).resolve().parents[3]
TOKENS = colour.TOKENS_CSS.read_text()
BODY_TAG = re.compile(r"<body[^>]*>")


def url_names(patterns=None, prefix=""):
    """Every URL name of the project with its namespace: the apps, the admin and the sign-in pages."""
    found = set()
    for entry in get_resolver().url_patterns if patterns is None else patterns:
        if isinstance(entry, URLResolver):
            space = f"{entry.namespace}:" if entry.namespace else ""
            found |= url_names(entry.url_patterns, prefix + space)
        elif entry.name:
            found.add(prefix + entry.name)
    return found


def request_for(name=None, **attrs):
    """A request the way a view sees it once the URL name `name` has matched."""
    request = RequestFactory().get("/en/")
    request.user = AnonymousUser()
    space, _, url_name = (name or "").rpartition(":")
    request.resolver_match = (
        SimpleNamespace(view_name=name, app_name=space, url_name=url_name) if name else None
    )
    for key, value in attrs.items():
        setattr(request, key, value)
    return request


def body_tag(response):
    return BODY_TAG.search(response.content.decode()).group(0)


def test_the_tracks_are_the_three_the_tokens_define():
    assert nav.TRACKS == colour.TRACKS == ("volunteer", "nonprofit", "business")
    for theme in ("light", "dark"):
        defined = colour.theme_colours(theme)
        for track in TRACKS:
            for name in (f"--track-{track}", f"--on-track-{track}", f"--track-{track}-text"):
                assert name in defined, (theme, name)


def test_every_url_name_has_exactly_one_track():
    names = url_names()
    assert len(names) > 300  # the walk reached every app, the admin and the sign-in pages
    tracks = {name: track_of(request_for(name)) for name in names}
    assert set(tracks.values()) == set(TRACKS)  # every track has pages and no page has another
    assert sorted(set(PAGE_TRACK) - names) == []  # no entry for a page that was renamed or removed
    assert set(PAGE_TRACK.values()) == {
        "nonprofit",
        "business",
    }  # every other page is the volunteer's
    assert sorted(name for name, track in tracks.items() if track != "volunteer") == sorted(
        PAGE_TRACK
    )


def test_a_page_that_matched_nothing_is_the_volunteers():
    assert track_of(request_for()) == "volunteer"  # the 404 page has no match


@pytest.mark.parametrize("kind", ("nonprofit", "business"))
def test_an_organisations_manage_pages_wear_its_kind_whatever_the_page(kind):
    org = SimpleNamespace(kind=kind, slug="the-org")
    for name in (
        "orgs:dashboard",
        "events:manage",
        "rewards:scan",
        "pages:nonprofits",
        "home:index",
    ):
        assert track_of(request_for(name, org=org)) == kind
    assert shell(request_for("orgs:dashboard", org=org))["track"] == kind


def test_a_view_can_name_its_own_track_and_only_a_track():
    assert track_of(request_for("orgs:page", track="business")) == "business"
    assert track_of(request_for("orgs:page", track="purple")) == "volunteer"


@pytest.mark.django_db
def test_visitors_and_members_are_volunteers(django_user_model):
    assert shell(request_for("pages:home"))["track"] == "volunteer"
    request = request_for("home:index")
    request.user = django_user_model(email="member@example.com")
    assert shell(request)["track"] == "volunteer"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("path", "track"),
    [
        ("/en/", "volunteer"),
        ("/en/find/", "volunteer"),
        ("/en/levels/", "volunteer"),
        ("/en/login/", "volunteer"),
        ("/en/no-such-page/", "volunteer"),
        ("/en/nonprofits/", "nonprofit"),
        ("/en/nonprofits/find/", "nonprofit"),
        ("/en/businesses/", "business"),
        ("/en/plans/", "business"),
        ("/he/", "volunteer"),
        ("/he/nonprofits/", "nonprofit"),
        ("/he/businesses/", "business"),
    ],
)
def test_every_page_carries_its_track_on_the_body_tag(client, path, track):
    response = client.get(path)
    tag = body_tag(response)
    assert tag.count("data-track=") == 1 and f'data-track="{track}"' in tag
    # the track is the same left to right and right to left
    assert ('dir="rtl"' in response.content.decode()[:300]) == path.startswith("/he/")


@pytest.mark.django_db
def test_members_and_organisations_carry_their_track(
    client, volunteer, org, owner, pledged, shop_owner
):
    client.force_login(volunteer)
    assert 'data-track="volunteer"' in body_tag(client.get(reverse("home:index")))
    for business, boss, kind in ((org, owner, "nonprofit"), (pledged, shop_owner, "business")):
        client.force_login(boss)
        manage = client.get(reverse("orgs:dashboard", kwargs={"org": business.slug}))
        assert manage.status_code == 200 and f'data-track="{kind}"' in body_tag(manage)
        client.logout()  # the public page wears the organisation's kind for any visitor
        public = client.get(reverse("orgs:page", kwargs={"org": business.slug}))
        assert public.status_code == 200 and f'data-track="{kind}"' in body_tag(public)


def track_rule(track):
    """(the dark regions the rule names again, its declarations) for a track's rule at the end of tokens.css."""
    css = re.sub(r"/\*.*?\*/", "", TOKENS, flags=re.S)
    found = re.search(
        rf'\[data-track="{track}"\],\s*\[data-track="{track}"\] :is\(([^)]*)\)\s*\{{([^}}]*)\}}',
        css,
    )
    assert found is not None, track
    regions = [part.strip() for part in found.group(1).split(",")]
    return regions, dict(re.findall(r"(--[a-z-]+):\s*([^;]+);", found.group(2)))


@pytest.mark.parametrize("track", ("nonprofit", "business"))
def test_a_tracks_rule_points_the_shared_tokens_at_its_own_colours(track):
    regions, declared = track_rule(track)
    assert declared == {
        "--accent": f"var(--track-{track})",
        "--on-accent": f"var(--on-track-{track})",
        "--accent-text": f"var(--track-{track}-text)",
        "--tone": f"var(--track-{track})",
        "--on-tone": f"var(--on-track-{track})",
        "--primary": f"var(--track-{track}-text)",
        "--tint": "color-mix(in oklab, var(--accent) 14%, var(--surface))",
        "--hover-tint": "var(--text)",
    }
    # a dark region reads the track again inside itself, or a browser without light-dark() shows light values there
    assert regions == colour.always_dark_rule()[0]


def test_a_volunteer_page_is_the_defaults():
    defaults = dict(re.findall(r"(--[a-z-]+):\s*([^;]+);", TOKENS.split("@supports not", 1)[0]))
    assert defaults["--accent"] == "var(--track-volunteer)"
    assert defaults["--on-accent"] == "var(--on-track-volunteer)"
    assert defaults["--accent-text"] == "var(--track-volunteer-text)"


WIRING = [  # the parts a track recolours: (sheet, selector, property, what its value reads)
    ("static/css/base.css", ".btn-primary", "background", "var(--accent)"),
    ("static/css/base.css", ".btn-primary", "color", "var(--on-accent)"),
    ("static/css/base.css", ".btn-primary:hover", "background", "var(--hover-tint"),
    (
        "apps/core/static/core/shell.css",
        '.topnav a[aria-current="page"]',
        "background",
        "var(--accent)",
    ),
    (
        "apps/core/static/core/shell.css",
        '.bottombar a[aria-current="page"]',
        "color",
        "var(--accent-text)",
    ),
    ("static/css/parts.css", ".chip", "background", "var(--tone"),
    ("static/css/parts.css", ".thermo, .progress", "--fill", "var(--level, var(--accent-text))"),
    ("static/css/components.css", ".page-head", "background", "var(--tone"),
    ("static/css/components.css", ".band", "background", "var(--tone"),
    ("static/css/components.css", ".band h2", "color", "var(--tone"),
]


@pytest.mark.parametrize(("sheet", "selector", "prop", "reads"), WIRING)
def test_the_parts_a_track_recolours_read_the_tokens_its_rule_sets(sheet, selector, prop, reads):
    rules = colour._rules((ROOT / sheet).read_text())
    assert reads in rules[selector][prop]
