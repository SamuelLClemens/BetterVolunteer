"""The kit is replaceable (TR2, docs/MASTER-PLAN.md section 22): new files and a new data file change every page that shows the character with no template edit; no template or style sheet names a kit file; every template that places a pose is listed here and proved; a kit that lacks a pose leaves its places empty without breaking a page."""

import copy
import re
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.events import services as events
from apps.events.tests.conftest import make_day
from apps.hours.models import HourEntry
from apps.mascot import kit
from apps.orgs.tests.conftest import make_user
from apps.pages import explainer, public
from apps.profiles import services as profiles

from .conftest import give_hours, replacement

ROOT = Path(__file__).resolve().parents[3]
TAG = re.compile(r"{%\s*mascot\s")
POSE_NAMED = re.compile(r'{%\s*mascot\s+"([\w-]+)"')
# Every template that places a pose, and the page that shows it (see `pages`). A slice that adds the tag to another template adds a line here.
PLACED = {
    "apps/core/templates/404.html": "the 404 page",
    "apps/home/templates/home/_welcome.html": "the welcome card of a brand-new member",
    "apps/events/templates/events/_joined.html": 'the "You are in" panel on a joined day',
    "apps/quests/templates/quests/_celebrate.html": "the level-up banner on the member home",
    "apps/quests/templates/quests/level_up.html": "the level-up page",
    "apps/quests/templates/quests/_milestone.html": "the milestone banner on the member home (V1)",
    "apps/nearme/templates/find/_empty.html": "Find with no result",
    "apps/hours/templates/hours/mine.html": "My hours before the first entry",
    "apps/core/templates/core/_sg_parts.html": "the style guide",
    "apps/pages/templates/pages/home.html": "the landing page (BV-HOME2)",
    "apps/pages/templates/pages/nonprofits.html": "the nonprofit page (BV-HOME3)",
    "apps/pages/templates/pages/businesses.html": "the business page (BV-HOME3)",
    "apps/pages/templates/pages/_explainer.html": "the About explainer (TR3)",
    "apps/profiles/templates/profiles/_header.html": "a profile whose owner chose a guide pose as the avatar (PV1c)",
    "apps/profiles/templates/profiles/look.html": "the profile layout page's avatar choices (PV1c)",
}


def get(user, path):
    browser = Client()
    if user:
        browser.force_login(user)
    response = browser.get(path)
    assert response.status_code in (200, 404), (path, response.status_code)
    return response.content.decode()


@pytest.fixture
def people(volunteer, second_volunteer, org, style_staff, monkeypatch, django_user_model):
    about = copy.deepcopy(public._about())
    about["about"].update(
        enabled=True,
        mission={"en": "We thank volunteers."},
        people=[{"name": "Sample Person", "role": {"en": "Founder"}}],
    )
    monkeypatch.setattr(public, "_about", lambda: about)  # About open, as the owner will have it
    monkeypatch.setattr(explainer, "enabled", lambda: True)
    give_hours(
        second_volunteer, org, 9
    )  # the first fruit level, reached today: the member home celebrates it
    profile = profiles.profile_for(second_volunteer)
    profile.avatar_pose = "wave"  # the guide stands in for the photo on their profile (PV1c)
    profile.save(update_fields=["avatar_pose"])
    steady = make_user(django_user_model, "steady")
    give_hours(steady, org, 90)  # level 5, reached long ago ...
    HourEntry.objects.filter(user=steady).update(decided_at=timezone.now() - timedelta(days=60))
    give_hours(steady, org, 12, first_day=20)  # ... and the 100 hours milestone today (V1)
    joined = make_day(org, country="IL")  # the other country, so Find stays empty for a US visitor
    events.join(steady, joined)  # the panel of a joined day (BV-JOINED1)
    return SimpleNamespace(
        new=volunteer,
        leveled=second_volunteer,
        staff=style_staff,
        milestone=steady,
        joined=joined,
    )


def about_page():
    """The About page with the explainer; a 404 here would show the 404 page's guide and prove nothing."""
    browser = Client()
    response = browser.get("/en/about/")
    assert response.status_code == 200
    return response.content.decode()


def pages(people):
    """The page that shows each template of PLACED, as the visitor sees it."""
    shown = {
        "apps/core/templates/404.html": get(None, "/en/no-such-page/"),
        "apps/home/templates/home/_welcome.html": get(people.new, "/en/home/"),
        "apps/events/templates/events/_joined.html": get(
            people.milestone, people.joined.get_absolute_url()
        ),
        "apps/quests/templates/quests/_celebrate.html": get(people.leveled, "/en/home/"),
        "apps/quests/templates/quests/level_up.html": get(
            people.leveled, reverse("quests:level_up")
        ),
        "apps/quests/templates/quests/_milestone.html": get(people.milestone, "/en/home/"),
        "apps/nearme/templates/find/_empty.html": get(None, reverse("nearme:find")),
        "apps/hours/templates/hours/mine.html": get(people.new, reverse("hours:mine")),
        "apps/core/templates/core/_sg_parts.html": get(people.staff, reverse("core:styleguide")),
        "apps/pages/templates/pages/home.html": get(None, "/en/"),
        "apps/pages/templates/pages/nonprofits.html": get(None, "/en/nonprofits/"),
        "apps/pages/templates/pages/businesses.html": get(None, "/en/businesses/"),
        "apps/pages/templates/pages/_explainer.html": about_page(),
        "apps/profiles/templates/profiles/_header.html": get(
            people.leveled, reverse("profiles:me")
        ),
        "apps/profiles/templates/profiles/look.html": get(people.new, reverse("profiles:look")),
    }
    assert set(shown) == set(PLACED)
    return shown


def sources(*patterns):
    """The files under the repository that match, leaving out vendored code, the virtual environment and other branches' worktrees (judged by the path inside the repository)."""
    skip = ("/vendor/", "/node_modules/", "/.venv/", "/.claude/", "/staticfiles/")
    return sorted(
        path
        for pattern in patterns
        for path in ROOT.glob(pattern)
        if path.is_file()
        and not any(part in "/" + path.relative_to(ROOT).as_posix() for part in skip)
    )


def templates():
    return sources("apps/**/templates/**/*.html", "templates/**/*.html")


@pytest.mark.django_db
def test_replacing_the_folder_and_the_data_file_changes_every_page_with_no_template_edit(
    people, replace_kit
):
    for template, html in pages(people).items():
        assert "/static/brand/mascot/" in html and "globe-headed superhero" in html, PLACED[
            template
        ]
    replace_kit(replacement())
    for template, html in pages(people).items():
        assert "/static/brand/replacement/hero-" in html and "REPLACED Captain Test" in html, (
            PLACED[template]
        )
        assert "/static/brand/mascot/" not in html and "globe-headed superhero" not in html, PLACED[
            template
        ]


@pytest.mark.django_db
def test_a_replacement_also_changes_the_right_to_left_pages(replace_kit, client):
    replace_kit(replacement())
    html = client.get("/he/no-such-page/").content.decode()
    assert (
        "hero-think.png" in html and "mascot--flip" in html and "/static/brand/mascot/" not in html
    )


@pytest.mark.django_db
def test_a_kit_without_a_pose_leaves_its_places_empty_and_every_page_still_opens(
    people, replace_kit
):
    replace_kit(replacement(poses=("wave",)))
    for template, html in pages(people).items():
        assert "globe-headed superhero" not in html, PLACED[template]
    assert 'data-pose="wave"' in get(people.new, "/en/home/")


@pytest.mark.django_db
def test_with_the_switch_off_no_page_shows_the_character_and_the_empty_state_keeps_its_icon(
    people, replace_kit
):
    replace_kit({**replacement(), "enabled": False})
    shown = pages(people)
    assert not [t for t, html in shown.items() if 'class="mascot ' in html]
    assert 'class="icon"' in shown["apps/hours/templates/hours/mine.html"]


def test_no_template_or_style_sheet_names_a_kit_file():
    named = {
        name
        for entry in kit.settings()["poses"].values()
        for name in (entry["file"], entry.get("rtl"))
        if name
    }
    needles = named | {kit.FOLDER}
    hits = [
        f"{path.relative_to(ROOT)}: {needle}"
        for path in sources(
            "apps/**/templates/**/*.html",
            "templates/**/*.html",
            "static/**/*.css",
            "apps/**/*.css",
            "static/**/*.js",
            "apps/**/*.js",
        )
        for needle in needles
        if needle in path.read_text(encoding="utf-8", errors="replace")
    ]
    assert not hits, 'name a pose with {% mascot "wave" %}, never a file: ' + "; ".join(hits)


def test_every_template_that_places_a_pose_is_listed_and_proved_here():
    using = {
        str(path.relative_to(ROOT))
        for path in templates()
        if TAG.search(path.read_text(encoding="utf-8"))
    }
    assert using == set(PLACED), "add the template and the page that shows it to PLACED and pages()"


def test_every_pose_a_template_names_is_in_the_kit():
    named = {
        pose
        for path in templates()
        for pose in POSE_NAMED.findall(path.read_text(encoding="utf-8"))
    }
    assert named and named <= set(kit.settings()["poses"]), named - set(kit.settings()["poses"])
