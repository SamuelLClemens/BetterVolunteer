"""The visit counter never reaches a page whose address carries a secret or a person's data, or that needs a sign-in (analytics slice): every named route is requested as a visitor and as a signed-in member with the counter switched on for the test host, and each page off the fixed list has no counter and exactly the policy it has with the counter off."""

import re

import pytest
from django.urls import URLResolver, get_resolver
from django.urls.resolvers import RegexPattern

from apps.core import analytics
from apps.pages import public

ENDPOINT = "https://bettervolunteer.goatcounter.com/count"
SAMPLE = {
    "int": "1",
    "slug": "x",
    "str": "x",
    "path": "x",
    "uuid": "00000000-0000-0000-0000-000000000000",
}
CONVERTER = re.compile(r"<(?:(\w+):)?\w+>")


def routes():
    """{URL name: (route, a sample address)} for every named route in the project; a route that is a regular expression (the admin's catch-all) is left out."""
    found = {}

    def walk(patterns, prefix, space):
        for entry in patterns:
            route = prefix + str(entry.pattern)
            if isinstance(entry, URLResolver):
                walk(
                    entry.url_patterns,
                    route,
                    space + (f"{entry.namespace}:" if entry.namespace else ""),
                )
            elif entry.name and not isinstance(entry.pattern, RegexPattern):
                sample = CONVERTER.sub(lambda m: SAMPLE[m.group(1) or "str"], route)
                found[space + entry.name] = (route, "/" + sample)

    walk(get_resolver().url_patterns, "", "")
    return found


def body(response):
    return b"".join(response.streaming_content) if response.streaming else response.content


def test_the_project_has_the_routes_this_test_walks():
    table = routes()
    assert len(table) > 150
    for name in (
        "card_verify",
        "account_sign_in_link",
        "waitlist:confirm",
        "social:invite",
        "media:image",
    ):
        assert "<" in table[name][0], name


def test_the_fixed_list_holds_no_address_with_a_secret_or_an_id_and_none_that_needs_a_sign_in(
    db, client
):
    table = routes()
    assert set(analytics.COUNTED) - table.keys() == set()
    for name in analytics.COUNTED & table.keys():
        route, path = table[name]
        assert "<" not in route, f"{name} has a variable part in its address"
        response = client.get(path)
        short = name.removeprefix("pages:")
        if short in public.HIDDEN and not public.is_open(short):
            assert response.status_code == 404, name  # L6b: waits for sign-off
            continue
        assert response.status_code == 200, f"{name} needs more than a visit"


@pytest.mark.parametrize("who", ["a visitor", "a signed-in member"])
def test_no_other_page_gets_the_counter_or_a_policy_that_differs(
    db, client, monkeypatch, volunteer, who
):
    client.raise_request_exception = (
        False  # junk sample values may break a view; its answer still has its policy
    )
    state = {"on": None}
    monkeypatch.setattr(analytics, "counter", lambda: state["on"])
    if who != "a visitor":
        client.force_login(volunteer)
    problems = []
    for name, (_, path) in routes().items():
        if name in analytics.COUNTED:
            continue
        state["on"] = None
        without = client.get(path)
        state["on"] = analytics.Counter(endpoint=ENDPOINT, hosts=frozenset({"testserver"}))
        counted = client.get(path)
        if b"goatcounter" in body(counted).lower():
            problems.append(f"{name}: the counter is on the page ({path})")
        if counted.headers.get("Content-Security-Policy") != without.headers.get(
            "Content-Security-Policy"
        ):
            problems.append(f"{name}: the policy changed ({path})")
    assert not problems, "\n".join(problems)
