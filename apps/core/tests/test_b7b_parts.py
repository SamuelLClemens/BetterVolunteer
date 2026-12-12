"""B7b: no template and no style sheet uses a part from before design system v3. `PRE_V3` is the closed list of what that means (each name with the v3 part that replaced it); the button colours are closed too: a button is primary, outline, ghost, danger or link, never a colour of its own."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SKIP = {".venv", ".claude", "vendor", ".shots", "node_modules", "staticfiles", "locale"}

# Retired part -> its v3 replacement. Add a name here when a later slice retires a part.
PRE_V3 = {
    "bubble": "list-rows (`.list-row`), as the member home feed",
    "bubble-when": "`small` inside a list row",
    "bubble-link": "a link inside a list row",
    "feed-item": "`list-row feed-row`",
    "btn-yellow": "`btn-outline`",
    "btn-green": "`btn-outline`",
    "btn-blue": "`btn-outline`",
    "btn-orange": "`btn-primary`",
    "btn-red": "`btn-outline`",
    "btn-count": "`chip`",
}
PRE_V3_PREFIXES = ("lk-",)  # the three B6 look pages, removed in B7b
BUTTONS = {"btn-primary", "btn-quiet", "btn-outline", "btn-ghost", "btn-danger", "btn-link"}


def files(pattern):
    # docs/design holds the static mock pages of the design study, with their own class names
    return [
        p
        for p in ROOT.rglob(pattern)
        if not SKIP & set(p.relative_to(ROOT).parts)
        and p.relative_to(ROOT).parts[:2] != ("docs", "design")
    ]


def template_classes():
    found = {}
    for path in files("*.html"):
        if "templates" not in path.relative_to(ROOT).parts:
            continue
        for value in re.findall(r'class="([^"]*)"', path.read_text()):
            for token in re.sub(r"\{[%{].*?[%}]\}", " ", value).split():
                found.setdefault(token, set()).add(str(path.relative_to(ROOT)))
    return found


def css_classes():
    found = {}
    for path in files("*.css"):
        for token in re.findall(
            r"(?<![\w-])\.([a-z][\w-]*)", re.sub(r"/\*.*?\*/", "", path.read_text(), flags=re.S)
        ):
            found.setdefault(token, set()).add(str(path.relative_to(ROOT)))
    return found


def retired(token):
    return token in PRE_V3 or token.startswith(PRE_V3_PREFIXES)


def test_no_template_uses_a_pre_v3_part():
    used = {t: sorted(p) for t, p in template_classes().items() if retired(t)}
    assert used == {}


def test_no_style_sheet_still_styles_a_pre_v3_part():
    left = {t: sorted(p) for t, p in css_classes().items() if retired(t)}
    assert left == {}


def test_every_button_is_one_of_the_v3_buttons():
    templates = {
        t: sorted(p)
        for t, p in template_classes().items()
        if t.startswith("btn-") and t not in BUTTONS
    }
    sheets = {
        t: sorted(p) for t, p in css_classes().items() if t.startswith("btn-") and t not in BUTTONS
    }
    assert templates == {} and sheets == {}


def test_the_retired_names_each_name_what_replaced_them():
    assert all(PRE_V3.values())
