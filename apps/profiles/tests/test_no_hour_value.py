"""Guard (owner's ruling of 2026-11-30, legal item 554): the site gives no volunteer hour a money value of its own on a profile, on the Impact page or in the data files (a business's own pledge per hour, BZ2, is item 555 and stays separate)."""

import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[3] / "data"
FORBIDDEN_KEYS = ("value_of_time", "value_enabled", "hourly_value")
FORBIDDEN_WORDS = ("Estimated value", "Value of the time given", "value of one volunteer hour")
ME, IMPACT = "/en/profile/", "/en/impact/"


def _keys(node):
    if isinstance(node, dict):
        for key, child in node.items():
            yield key
            yield from _keys(child)
    elif isinstance(node, list):
        for child in node:
            yield from _keys(child)


def _assert_no_value(html):
    for word in FORBIDDEN_WORDS:
        assert word not in html


def test_no_data_file_holds_a_value_of_an_hour():
    for path in sorted(DATA.rglob("*.json")):
        found = [k for k in _keys(json.loads(path.read_text())) if k in FORBIDDEN_KEYS]
        assert not found, f"{path.name} holds {found}"


def test_a_profile_shows_no_money_value_with_every_c10b_switch_on(
    client, climber, public_vera, share_switch
):
    share_switch(card_enabled=True, linkedin_enabled=True)
    client.force_login(climber)
    _assert_no_value(client.get(ME).content.decode())
    _assert_no_value(client.get(f"/en/u/{public_vera.handle}/").content.decode())


def test_the_impact_page_has_no_value_tile(client, db):
    html = client.get(IMPACT).content.decode()
    assert "What volunteers have done together" in html
    _assert_no_value(html)
