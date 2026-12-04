"""CG2: the calendar searches by place and interest (a plain GET form on the calendar page)."""

from apps.events.tests.conftest import make_day
from apps.events.tests.test_cg1_views import at_nine, get


def test_the_calendar_has_a_place_and_interest_search_form(client, org):
    html = get(client).content.decode()
    assert 'name="near"' in html and 'name="within"' in html
    assert 'name="part"' in html and 'name="length"' in html and 'name="online"' in html
    assert "Search volunteer days" in html


def test_a_place_search_narrows_the_calendar_and_keeps_the_view(client, org):
    start, end = at_nine()
    make_day(org, title="Austin pantry", starts_at=start, ends_at=end)
    html = get(client, view="agenda", near="78701", within="10").content.decode()
    assert "Austin pantry" in html
    assert 'value="78701"' in html
    assert 'name="view" value="agenda"' in html
    far = get(client, view="agenda", near="10001", within="10").content.decode()
    assert "Austin pantry" not in far


def test_an_unknown_place_says_so(client, db):
    html = get(client, near="Nowhereville Qx").content.decode()
    assert "could not find that place" in html
