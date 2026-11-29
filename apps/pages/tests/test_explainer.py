"""The About explainer (TR3): it ships OFF behind data/explainer.json and never opens the About page; with it on, six real-text captions play in English and Hebrew; motion lives only where the visitor has not asked for less; no inline style or script; the cycle is 70 seconds."""

import copy
import re
from pathlib import Path

import pytest

from apps.pages import explainer, public

STATIC = Path(__file__).resolve().parents[1] / "static" / "pages"
PARTIAL = Path(__file__).resolve().parents[1] / "templates" / "pages" / "_explainer.html"
CAPTIONS_EN = (
    "Hi! I help people find good to do, close to home.",
    "Tell me what you care about. I find it near you.",
    "One tap to join. Check in when you arrive.",
    "Every verified hour counts.",
    "Meet people who care like you do. Bring your friends.",
    "Where do you start?",
)
CAPTIONS_HE = (
    "היי! אני עוזר לאנשים למצוא מעשים טובים, קרוב לבית.",
    "ספרו לי מה חשוב לכם. אני אמצא את זה קרוב אליכם.",
    "לחיצה אחת כדי להצטרף. מדווחים הגעה כשמגיעים.",
    "כל שעה מאומתת נחשבת.",
    "פוגשים אנשים שאכפת להם כמוכם. מביאים חברים.",
    "מאיפה מתחילים?",
)


@pytest.fixture
def about_open(monkeypatch):
    """About open with synthetic content, the explainer switch as each test sets it."""
    about = copy.deepcopy(public._about())
    about["about"].update(
        enabled=True,
        mission={"en": "We thank volunteers."},
        people=[{"name": "Sample Person", "role": {"en": "Founder"}}],
    )
    monkeypatch.setattr(public, "_about", lambda: about)
    return about


@pytest.fixture
def explainer_on(monkeypatch):
    monkeypatch.setattr(explainer, "enabled", lambda: True)


def test_the_explainer_ships_off_and_asks_for_the_legal_items():
    assert explainer.enabled() is False


@pytest.mark.django_db
def test_off_the_about_page_is_as_before(client, about_open):
    html = client.get("/en/about/").content.decode()
    assert "Sample Person" in html and 'class="explainer"' not in html


@pytest.mark.django_db
def test_on_does_not_open_the_about_page(client, explainer_on):
    assert client.get("/en/about/").status_code == 404  # no mission, person or switch yet


@pytest.mark.django_db
def test_on_six_real_text_captions_play_in_english(client, about_open, explainer_on):
    html = client.get("/en/about/").content.decode()
    assert html.count('class="scene ') == 6
    assert all(f'<span class="scene__line">{line}</span>' in html for line in CAPTIONS_EN)
    assert "pages/explainer-motion.css" in html and 'id="explainer-pause"' in html
    assert 'data-pose="wave"' in html and "<text" not in html  # captions are HTML, not SVG text


@pytest.mark.django_db
def test_on_the_hebrew_page_has_hebrew_captions_and_runs_right_to_left(
    client, about_open, explainer_on
):
    html = client.get("/he/about/").content.decode()
    assert 'dir="rtl"' in html and "-rtl" in html  # the character drawn facing the text
    assert all(f'<span class="scene__line">{line}</span>' in html for line in CAPTIONS_HE)


def test_motion_is_only_for_a_visitor_who_has_not_asked_for_less():
    still = (STATIC / "explainer.css").read_text("utf-8")
    assert "animation" not in still and "@keyframes" not in still
    motion = re.sub(
        r"/\*.*?\*/", "", (STATIC / "explainer-motion.css").read_text("utf-8"), flags=re.S
    )
    media = motion.index("@media (prefers-reduced-motion: no-preference)")
    assert motion.index("animation") > media  # nothing moves outside the guard
    before_keyframes = motion[media : motion.index("@keyframes")]
    assert before_keyframes.count("{") == before_keyframes.count("}")  # the guard is closed here
    assert "animation" not in motion[motion.index("@keyframes") :]


def test_the_cycle_is_seventy_seconds_and_the_scenes_follow_each_other():
    motion = (STATIC / "explainer-motion.css").read_text("utf-8")
    starts = [float(x) for x in re.findall(r"\.scene--\d \{ --at: ([\d.]+)s; \}", motion)]
    assert len(starts) == 6 and starts == sorted(starts) and starts[0] == 0
    steps = {round(b - a, 2) for a, b in zip(starts, starts[1:], strict=False)}
    assert steps <= {11.66, 11.67}
    assert round(starts[-1] + 70 / 6) == 70
    assert "animation: scene 70s linear infinite backwards" in motion


def test_no_inline_style_or_script_and_no_hard_coded_colour():
    html = PARTIAL.read_text("utf-8")
    assert " style=" not in html and "<script" not in html and "onclick" not in html
    for name in ("explainer.css", "explainer-motion.css"):
        css = (STATIC / name).read_text("utf-8")
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(", css), name
