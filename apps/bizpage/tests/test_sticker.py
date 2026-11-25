"""The window sticker (BZ1; item 167): 404 while its switch is off, for a nonprofit and for a stranger; the team of an approved, pledged business reads it; the code opens the business's page at its plain address; the page says what is missing instead of printing a sticker that promises nothing."""

from django.urls import reverse
from django.utils.safestring import mark_safe

from apps.rewards import pledges

from .. import pictures, sticker


def window(business):
    return reverse("bizpage:sticker", args=[business.slug])


def test_the_sticker_answers_404_while_its_switch_is_off(client, pledged, shop_owner):
    client.force_login(shop_owner)
    assert client.get(window(pledged)).status_code == 404


def test_a_stranger_and_a_visitor_and_a_nonprofit_get_nothing(
    client, pledged, org, owner, stranger, all_on
):
    client.force_login(stranger)
    assert client.get(window(pledged)).status_code == 404
    client.logout()
    assert client.get(window(pledged)).status_code == 302  # sent to log in
    client.force_login(owner)
    assert client.get(reverse("bizpage:sticker", args=[org.slug])).status_code == 404


def test_the_team_reads_the_sticker_and_its_code_opens_the_plain_page(
    client, pledged, staff_user, all_on, monkeypatch
):
    asked = []
    monkeypatch.setattr(
        sticker.rotating, "svg", lambda url: asked.append(url) or mark_safe("<svg>QR</svg>")
    )
    client.force_login(staff_user)  # any member of the team may print it
    html = client.get(window(pledged)).content.decode()
    assert asked == [f"http://testserver/en/o/{pledged.slug}/"]  # nothing added: no tracking
    assert '<h2 class="sticker-name">Corner Shop</h2>' in html and "<svg>QR</svg>" in html
    assert f"{pledged.pledge.discount_text} off for every Active volunteer" in html
    assert "Scan to see how it works" in html and f"testserver/en/o/{pledged.slug}/" in html
    assert "data-print hidden" in html and "bizpage/sticker.js" in html


def test_the_logo_and_tier_show_while_their_switches_are_on(
    client, pledged, shop_owner, upload, page_switch
):
    pictures.replace(shop_owner, pledged, pictures.LOGO, upload())
    client.force_login(shop_owner)
    page_switch(sticker_enabled=True)
    html = client.get(window(pledged)).content.decode()
    assert "sticker-logo" not in html and "Supporter" not in html
    page_switch(sticker_enabled=True, images_enabled=True, tiers_enabled=True)
    pledged.refresh_from_db()
    html = client.get(window(pledged)).content.decode()
    assert f'class="sticker-logo" src="/images/{pledged.logo.key}/"' in html and "Supporter" in html


def test_without_a_pledge_the_page_says_so_and_prints_no_sticker(
    client, shop, shop_owner, page_switch
):
    page_switch(sticker_enabled=True)
    client.force_login(shop_owner)
    html = client.get(window(shop)).content.decode()
    assert "needs your pledge first" in html and "Take the pledge" in html
    assert 'class="sticker"' not in html and "data-print" not in html
    pledges.take(
        shop_owner, shop, category="grocery", address="1 Main Street", latitude=1, longitude=1
    )
    pledges.end(shop_owner, shop)
    assert "needs your pledge first" in client.get(window(shop)).content.decode()


def test_before_approval_the_page_says_so_and_prints_no_sticker(client, pending_shop, page_switch):
    page_switch(sticker_enabled=True)
    boss = pending_shop.memberships.get(role="owner").user
    pledges.take(
        boss, pending_shop, category="grocery", address="1 Main Street", latitude=1, longitude=1
    )
    client.force_login(boss)
    html = client.get(window(pending_shop)).content.decode()
    assert "ready once we approve your business" in html and 'class="sticker"' not in html


def test_the_real_code_is_an_inline_svg_of_the_address(rf, pledged, all_on):
    request = rf.get("/")
    parts = sticker.build(request, pledged)
    assert str(parts["qr"]).startswith("<svg") and "script" not in str(parts["qr"]).lower()
    assert parts["address"] == f"testserver/en/o/{pledged.slug}/"
