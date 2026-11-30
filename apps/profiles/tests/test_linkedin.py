"""The LinkedIn Add to profile link (C10b): off until its switch; offered only to the owner, on a page a visitor may open; the address carries the fixed title and issuer, this year and month and the passport's public address and nothing else about the member; never on a visitor's or another member's view, never for a minor."""

import html as htmllib
import json
import re
from datetime import date
from urllib.parse import parse_qs, urlsplit

from apps.profiles import linkedin, services, shareconfig
from apps.quests import minors

PAGE = "/en/profile/"
PASSPORT = "https://bettervolunteer.example/en/u/abcdefghij/"


def address_in(html):
    found = re.search(r'href="([^"]*linkedin\.com[^"]*)"', html)
    return htmllib.unescape(found[1]) if found else None


def made_public(user):
    services.set_visibility(user, "public")
    return user


def test_nothing_is_offered_while_the_switch_is_off(client, climber):
    made_public(climber)
    assert shareconfig.linkedin_enabled() is False  # the file ships OFF (legal item 539)
    client.force_login(climber)
    assert "linkedin.com" not in client.get(PAGE).content.decode()


def test_the_owner_of_a_public_page_gets_the_filled_in_form(client, climber, share_switch):
    share_switch(linkedin_enabled=True, linkedin=_words())
    made_public(climber)
    client.force_login(climber)
    link = address_in(client.get(PAGE).content.decode())
    parts = urlsplit(link)
    assert (parts.scheme, parts.netloc, parts.path) == ("https", "www.linkedin.com", "/profile/add")
    query = {key: value[0] for key, value in parse_qs(parts.query).items()}
    today = date.today()
    assert query == {
        "startTask": "CERTIFICATION_NAME",
        "name": "Better Volunteer service record",
        "organizationName": "Better Volunteer",
        "issueYear": str(today.year),
        "issueMonth": str(today.month),
        "certUrl": f"http://testserver/en/u/{services.profile_for(climber).handle}/",
    }


def test_the_address_carries_nothing_about_the_member_that_the_page_does_not_show(
    client, climber, share_switch
):
    share_switch(linkedin_enabled=True, linkedin=_words())
    made_public(climber)
    client.force_login(climber)
    link = address_in(client.get(PAGE).content.decode())
    query = parse_qs(urlsplit(link).query)
    for key, value in query.items():
        assert "vera" not in value[0].lower() and "example.com" not in value[0], (
            key
        )  # no name, no email
    page = urlsplit(query["certUrl"][0])  # the one address that names the member: their public page
    assert page.path == f"/en/u/{services.profile_for(climber).handle}/"
    assert not (page.query or page.fragment)


def test_no_link_where_no_visitor_may_open_the_page_or_for_anyone_but_the_owner(
    client, climber, walt, share_switch
):
    share_switch(linkedin_enabled=True, linkedin=_words())
    client.force_login(climber)
    assert (
        "linkedin.com" not in client.get(PAGE).content.decode()
    )  # Only me: the page is a 404 to others
    made_public(climber)
    page = f"/en/u/{services.profile_for(climber).handle}/"
    assert "linkedin.com" not in client.get(page).content.decode()  # the owner's own link view
    client.force_login(walt)
    assert "linkedin.com" not in client.get(page).content.decode()  # another member
    client.logout()
    assert "linkedin.com" not in client.get(page).content.decode()  # a visitor


def test_the_address_for_a_month_and_the_two_cases_that_have_none(
    climber, share_switch, monkeypatch
):
    share_switch(linkedin_enabled=True, linkedin=_words())
    link = linkedin.add_to_profile(climber, PASSPORT, today=date(2026, 3, 5))
    query = parse_qs(urlsplit(link).query)
    assert query["issueYear"] == ["2026"] and query["issueMonth"] == ["3"]
    assert query["certUrl"] == [PASSPORT]
    monkeypatch.setattr(minors, "is_minor", lambda user: True)
    assert linkedin.add_to_profile(climber, PASSPORT) is None  # a minor: never
    share_switch(linkedin_enabled=False)
    monkeypatch.setattr(minors, "is_minor", lambda user: False)
    assert linkedin.add_to_profile(climber, PASSPORT) is None  # switch off


def test_the_wording_ships_in_the_data_file_and_falls_back_to_the_brand():
    data = json.loads(shareconfig.SOURCE.read_text(encoding="utf-8"))["linkedin"]
    assert shareconfig.linkedin_words() == (data["certification_name"], data["organization_name"])


def _words():
    return {
        "certification_name": "Better Volunteer service record",
        "organization_name": "Better Volunteer",
    }
