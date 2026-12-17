"""BV-A11Y2: what a screen reader and a keyboard need from the shared page parts: a valid Details list, headings in order on the Calendar, an account menu named after what it shows, one name for each region, and a focused link clear of the header and the bottom bar."""

from html.parser import HTMLParser
from pathlib import Path

import pytest
from django.urls import reverse

from .conftest import detail_url

ROOT = Path(__file__).resolve().parents[3]
VOID = {"img", "input", "br", "link", "meta", "hr", "source", "use", "wbr", "col", "area"}


class Outline(HTMLParser):
    """The page as the checks need it: each term's parents, the headings in order, and the labelled regions."""

    def __init__(self, html):
        super().__init__()
        self.open, self.terms, self.headings, self.regions, self.texts = [], [], [], [], {}
        self.list_children = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self.open and self.open[-1][0] == "dl":
            self.list_children.append(tag)
        if tag in ("dt", "dd"):
            self.terms.append([name for name, _ in self.open[-2:]])
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.headings.append(int(tag[1]))
        if tag == "section" and "aria-labelledby" in attrs:
            self.regions.append(attrs["aria-labelledby"])
        if tag not in VOID:
            self.open.append((tag, attrs.get("id")))

    def handle_endtag(self, tag):
        if tag in [name for name, _ in self.open]:
            while self.open.pop()[0] != tag:
                pass

    def handle_data(self, data):
        for _, name in self.open:
            if name:
                self.texts[name] = self.texts.get(name, "") + data


def outline(client, url):
    response = client.get(url)
    assert response.status_code == 200
    return Outline(response.content.decode())


def test_the_details_list_holds_only_rows_of_a_term_and_its_value(client, day):
    page = outline(client, detail_url(day))
    assert page.terms and set(page.list_children) <= {"div", "dt", "dd"}
    for parents in page.terms:
        assert parents[-1] == "dl" or parents == ["dl", "div"]


@pytest.mark.parametrize("view", ["month", "week", "day", "agenda"])
def test_the_calendar_headings_never_skip_a_level(client, day, view):
    levels = outline(client, f"{reverse('events:calendar')}?view={view}").headings
    assert levels[0] == 1
    assert all(after - before <= 1 for before, after in zip(levels, levels[1:], strict=False)), (
        levels
    )


def test_the_account_menu_is_named_after_the_name_it_shows(client, day, volunteer):
    client.force_login(volunteer)
    html = client.get(detail_url(day)).content.decode()
    summary = html.split('<details class="account">')[1].split("</summary>")[0]
    assert "aria-label" not in summary
    shown = summary.index(f'<span class="account-name">{volunteer.display_name or volunteer.email}')
    assert shown < summary.index('<span class="visually-hidden">Account menu')


def test_no_two_regions_of_the_impact_page_share_a_name(client, volunteer):
    client.force_login(volunteer)
    page = outline(client, reverse("profiles:impact"))
    names = [page.texts[region].strip() for region in page.regions]
    assert names and len(names) == len(set(names))


def test_the_impact_panel_keeps_its_name_on_the_profile(client, volunteer):
    client.force_login(volunteer)
    assert "impact-title" in outline(client, reverse("profiles:me")).regions


def test_a_focused_link_scrolls_clear_of_both_bars_and_a_chip_is_a_full_target():
    base = (ROOT / "static/css/base.css").read_text()
    page = base.split("\nhtml {")[1].split("}")[0]
    assert "scroll-padding-block-start: calc(var(--topbar-h)" in page
    section = base.split("section[id] {")[1].split("}")[0]
    assert "--topbar-h" not in section  # the two add up: an anchor would land too low
    rule = base.split("html:has(> .has-bar) {")[1].split("}")[0]
    assert "scroll-padding-block-end" in rule and "var(--bottombar-h)" in rule
    month = (ROOT / "apps/events/static/events/calmonth.css").read_text()
    assert "min-block-size: 24px" in month.split(".cv-chip {")[1].split("}")[0]


def test_an_icon_in_the_joined_panel_stands_level_with_the_first_line():
    css = (ROOT / "apps/events/static/events/joined.css").read_text()
    for rule in (".joined-next li {", ".joined-next li > .fact-link {"):
        assert "align-items: flex-start" in css.split(rule)[1].split("}")[0]
