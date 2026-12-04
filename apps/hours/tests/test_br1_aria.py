"""BR1: help text and errors of the Log hours form carry the ids that `aria-describedby` points at, and the Date starts on today."""

import re
from html.parser import HTMLParser

from django.urls import reverse
from django.utils import timezone


class Ids(HTMLParser):
    """Collects every id and every id named by an aria-describedby."""

    def __init__(self):
        super().__init__()
        self.ids, self.refs, self.invalid = set(), [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if a.get("aria-describedby"):
            self.refs += a["aria-describedby"].split()
        if a.get("aria-invalid") == "true":
            self.invalid.append(a.get("id"))


def read(html):
    parser = Ids()
    parser.feed(html)
    return parser


def test_every_describedby_id_resolves_on_the_log_form(client, org, volunteer):
    client.force_login(volunteer)
    page = read(client.get(reverse("hours:new") + f"?org={org.slug}").content.decode())
    assert page.refs, "the form has help text, so it names at least one id"
    assert [r for r in page.refs if r not in page.ids] == []


def test_a_field_with_an_error_is_invalid_and_points_at_its_error_list(client, org, volunteer):
    client.force_login(volunteer)
    response = client.post(reverse("hours:new"), {"org": org.pk, "worked_on": "not a date"})
    page = read(response.content.decode())
    assert "id_worked_on" in page.invalid
    assert "id_worked_on_error" in page.ids
    assert re.search(r'aria-describedby="[^"]*id_worked_on_error', response.content.decode())
    assert [r for r in page.refs if r not in page.ids] == []


def test_the_date_starts_on_today(client, org, volunteer):
    client.force_login(volunteer)
    html = client.get(reverse("hours:new") + f"?org={org.slug}").content.decode()
    assert f'value="{timezone.now().date().isoformat()}"' in html
