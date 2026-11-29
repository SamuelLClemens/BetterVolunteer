"""The sponsor line on days, quests and a business page (BZ3): always under the word Sponsored, only while its switches are on, never for a minor or an ad-free member, and every template that can draw a sponsor is on a list a test keeps."""

import re
from pathlib import Path

import pytest
from django.template.loader import render_to_string
from django.test import RequestFactory

from apps.events.tests.conftest import make_day
from apps.orgs.models import Organization
from apps.quests import minors
from apps.quests.quest import Quest
from apps.sponsors.models import AdFreeMembership

from .conftest import sponsor

pytestmark = pytest.mark.django_db
LINE = '<span class="chip">Sponsored</span> <a href="/en/o/corner-shop/" rel="sponsored">by Corner Shop</a>'
ROOT = Path(__file__).resolve().parents[3]
TAG = re.compile(r"\{%\s*sponsored_(?:day|quest|goal)\b")
# Every template that asks for a sponsor line: a new surface fails the test below until it is listed here, on purpose.
SURFACES = {
    "events/_day.html",
    "events/detail.html",
    "quests/_quest.html",
    "quests/goals.html",
    "bizpage/_sponsored.html",
}


def read(client, url):
    return client.get(url).content.decode()


def every_link_is_labelled(html):
    """Each sponsor link sits right after the chip that says Sponsored."""
    links = [m.start() for m in re.finditer(r'<a [^>]*rel="sponsored"', html)]
    assert links, "no sponsor line was drawn"
    for start in links:
        assert html[:start].endswith('<span class="chip">Sponsored</span> ')


@pytest.fixture
def day(shop, org):
    held = make_day(org)
    sponsor(shop, "day", held)
    return held


def test_a_sponsored_day_names_its_sponsor_under_the_word_sponsored(client, day, org, both_on):
    detail, nonprofit_page = (
        read(client, day.get_absolute_url()),
        read(client, org.get_absolute_url()),
    )
    for html in (detail, nonprofit_page):
        assert LINE in html
        every_link_is_labelled(html)
    assert (
        'class="sponsored-by day-notice"' in detail
    )  # on the day's own page it is a notice under the head


def test_each_kind_waits_for_its_own_switch(client, day, org, sponsored_switch):
    sponsored_switch(ads_enabled=True, sponsored_quests_enabled=True)  # days off
    assert "Sponsored" not in read(client, day.get_absolute_url())
    sponsored_switch(ads_enabled=True, sponsored_days_enabled=True)
    assert LINE in read(client, day.get_absolute_url())
    sponsored_switch(sponsored_days_enabled=True)  # Sponsored slots off
    assert "sponsored-by" not in read(client, day.get_absolute_url())


def test_nothing_shows_while_everything_is_off(client, day, org):
    for url in (day.get_absolute_url(), org.get_absolute_url()):
        assert "sponsored-by" not in read(client, url)


def test_a_day_the_nonprofit_has_not_agreed_to_shows_nothing(client, shop, org, both_on):
    held = make_day(org)
    sponsor(shop, "day", held, host_agreed=False)
    assert "sponsored-by" not in read(client, held.get_absolute_url())


def test_an_ordinary_member_sees_it_but_an_ad_free_member_and_a_minor_do_not(
    client, day, both_on, django_user_model, monkeypatch
):
    adult, free, teen = (
        django_user_model.objects.create_user(f"{n}@example.com") for n in ("adult", "free", "teen")
    )
    AdFreeMembership.objects.create(user=free)
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == teen.pk)
    for member, sees in ((adult, True), (free, False), (teen, False)):
        client.force_login(member)
        assert (LINE in read(client, day.get_absolute_url())) is sees


def test_a_business_page_lists_what_it_sponsors_and_labels_each_item(client, shop, day, both_on):
    sponsor(shop, "quest", "teach")
    html = read(client, shop.get_absolute_url())
    assert 'id="sponsored-title">Sponsored by this business</h2>' in html
    assert "Pantry shift" in html and "Teach or mentor" in html
    assert html.count(LINE) == 2  # the day's card and the quest's card
    every_link_is_labelled(html)


def test_a_business_name_is_escaped_in_the_sponsor_line(client, shop, day, both_on):
    Organization.objects.filter(pk=shop.pk).update(name="<b>Corner</b>")
    html = read(client, day.get_absolute_url())
    assert "by &lt;b&gt;Corner&lt;/b&gt;</a>" in html and "<b>Corner</b>" not in html


def test_the_dashboard_calendar_of_a_business_marks_the_days_it_sponsors(
    shop, org, sponsored_switch
):
    from django.utils import timezone

    from apps.orgs import dashboard

    held = make_day(org, starts_at=timezone.now())
    sponsor(shop, "day", held)
    marked = lambda: sum(  # noqa: E731
        cell.count
        for week in dashboard.month_calendar(shop, timezone.localdate(), "").weeks
        for cell in week
    )
    sponsored_switch(ads_enabled=True, sponsored_days_enabled=True)
    assert marked() == 1
    sponsored_switch()  # off: the calendar is as it was
    assert marked() == 0


def test_a_business_page_lists_nothing_while_its_switches_are_off(client, shop, day):
    assert "sponsored-title" not in read(client, shop.get_absolute_url())


def test_a_sponsored_quest_card_names_its_sponsor_under_the_word_sponsored(shop, both_on):
    sponsor(shop, "quest", "giving-tuesday")
    request = RequestFactory().get("/")
    request.user = type("Anon", (), {"is_authenticated": False})()
    quest = Quest("giving-tuesday", "GivingTuesday", "Give a day.", False)
    html = render_to_string("quests/_quest.html", {"quest": quest}, request=request)
    assert LINE in html
    every_link_is_labelled(html)
    other = Quest("teach", "Teach or mentor", "Teach.", False)
    assert "sponsored-by" not in render_to_string(
        "quests/_quest.html", {"quest": other}, request=request
    )


def test_every_template_that_draws_a_sponsor_goes_through_the_one_labelled_partial():
    found, readers = set(), set()
    for path in ROOT.glob("apps/*/templates/**/*.html"):
        text = path.read_text(encoding="utf-8")
        name = "/".join(path.parts[path.parts.index("templates") + 1 :])
        if TAG.search(text):
            found.add(name)
        if "item.business" in text:
            readers.add(name)
    assert found == SURFACES
    assert readers == {
        "sponsors/_sponsored.html"
    }  # only the partial turns a sponsor into words, and it adds the label
