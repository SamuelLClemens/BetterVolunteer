"""Screens pack B: the invite card keeps its width, the bottom bar never clips a label, and the time zone label shows only where a country has several zones."""

import re
from datetime import UTC, datetime
from pathlib import Path

from django.template import Context, Template

ROOT = Path(__file__).resolve().parents[3]
STATIC = ROOT / "apps"


def rule(css, selector):
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert match, selector
    return match.group(1)


def test_the_home_sections_fill_the_page_column():
    css = (STATIC / "home/static/home/side.css").read_text()
    assert "inline-size: 100%" in rule(css, "main.home > .section")


def test_a_bottom_bar_label_wraps_instead_of_being_cut():
    css = (STATIC / "core/static/core/shell.css").read_text()
    body = rule(css, ".bottombar span")
    assert "ellipsis" not in body and "nowrap" not in body and "overflow: hidden" not in body
    assert "overflow-wrap" in body


def zone(name, locale_zone):
    stamp = datetime(2035, 1, 16, 18, 0, tzinfo=UTC)
    template = Template(
        "{% load tz zonelabel %}{% timezone z %}{{ t|zone_label }}{% endtimezone %}"
    )
    return template.render(Context({"z": locale_zone, "t": stamp}))


def test_israel_shows_no_zone_label_and_the_united_states_does():
    assert zone("il", "Asia/Jerusalem") == ""
    assert zone("us", "America/Chicago") == "CST"
