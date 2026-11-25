"""A business's public page (BZ1): the logo, banner, contact, pledge and tier show only while their own switches are on, a business with no live pledge keeps the old empty state, a nonprofit's page is untouched, and the contact lines are written on the page settings only while the contact switch is on."""

from django.urls import reverse

from apps.rewards import pledges

from .. import pictures


def read(client, business):
    return client.get(business.get_absolute_url()).content.decode()


def dress(business, boss, upload):
    """A logo, a banner and a contact for the business, written straight to the rows."""
    pictures.replace(boss, business, pictures.LOGO, upload())
    pictures.replace(boss, business, pictures.BANNER, upload((1600, 600)))
    business.contact_email, business.contact_phone = "hello@example.com", "+1 512 555 0100"
    business.save()
    business.refresh_from_db()


def test_a_pledged_business_page_shows_every_part_while_its_switches_are_on(
    client, pledged, shop_owner, upload, all_on
):
    dress(pledged, shop_owner, upload)
    html = read(client, pledged)
    assert f'class="org-logo" src="/images/{pledged.logo.key}/"' in html
    assert 'class="rich-cover"' in html and f"/images/{pledged.banner.key}/" in html
    assert "mailto:hello@example.com" in html and "tel:+1 512 555 0100" in html
    assert "How this business thanks volunteers" in html and pledged.pledge.discount_text in html
    assert 'class="chip tier tier-supporter">Supporter</span>' in html


def test_each_part_waits_for_its_own_switch(client, pledged, shop_owner, upload, page_switch):
    page_switch(images_enabled=True, contact_enabled=True, tiers_enabled=True)
    dress(pledged, shop_owner, upload)
    page_switch()  # every switch off
    html = read(client, pledged)
    assert "org-logo" not in html and "rich-cover" not in html
    assert "hello@example.com" not in html and "Supporter" not in html
    assert "How this business thanks volunteers" in html  # the pledge is already public on Perks
    page_switch(contact_enabled=True)
    html = read(client, pledged)
    assert "mailto:hello@example.com" in html and "org-logo" not in html and "Supporter" not in html


def test_a_business_without_a_live_pledge_keeps_the_old_empty_state(
    client, shop, shop_owner, all_on
):
    html = read(client, shop)
    assert "No rewards are on offer yet" in html and "How this business thanks" not in html
    pledges.take(
        shop_owner, shop, category="grocery", address="1 Main Street", latitude=1, longitude=1
    )
    assert "How this business thanks volunteers" in read(client, shop)
    pledges.end(shop_owner, shop)
    html = read(client, shop)
    assert "No rewards are on offer yet" in html and "Supporter" not in html


def test_a_nonprofit_page_is_untouched(client, org, all_on):
    html = read(client, org)
    assert "org-logo" not in html and "bizpage.css" not in html and "How this business" not in html
    assert "No volunteer days are listed yet" in html


def test_a_page_that_is_not_approved_shows_none_of_it_even_to_its_team(
    client, pending_shop, all_on
):
    boss = pending_shop.memberships.get(role="owner").user
    pledges.take(
        boss, pending_shop, category="grocery", address="1 Main Street", latitude=1, longitude=1
    )
    client.force_login(boss)
    html = read(client, pending_shop)
    assert "Only your team can see this page until it is approved." in html
    assert "How this business thanks" not in html and "Supporter" not in html


def test_the_directory_link_and_the_report_links(
    client, pledged, shop_owner, stranger, upload, page_switch
):
    page_switch(images_enabled=True, directory_enabled=True)
    pledged.city = "Brooklyn, NY"
    pledged.save()
    dress(pledged, shop_owner, upload)
    html = read(client, pledged)
    assert 'href="/en/give-back/?metro=nyc"' in html
    assert "More businesses that give back around New York City" in html
    assert "Report this logo" not in html  # a visitor has no report links
    client.force_login(stranger)
    html = read(client, pledged)
    assert f"/report/image/{pledged.logo.key}/" in html and "Report this banner" in html
    page_switch(images_enabled=True)  # directory off
    assert "More businesses that give back" not in read(client, pledged)


def test_a_business_in_no_metro_links_to_the_whole_directory(client, pledged, page_switch):
    page_switch(directory_enabled=True)  # Austin is in no listed metro
    html = read(client, pledged)
    assert 'href="/en/give-back/"' in html and "More businesses that give back</a>" in html


def test_the_contact_lines_are_written_only_while_the_business_switch_is_on(
    client, shop, shop_owner, page_switch
):
    edit = reverse("orgs:edit", args=[shop.slug])
    client.force_login(shop_owner)
    html = client.get(edit).content.decode()
    assert (
        "Public contact email" not in html
    )  # a nonprofit's switch (NP1) is on, a business has its own
    page_switch(contact_enabled=True)
    assert "Public contact email" in client.get(edit).content.decode()
    data = {
        "name": shop.name,
        "summary": "",
        "description": "",
        "country": "US",
        "city": "Austin",
        "website": "",
        "contact_email": "hello@example.com",
        "contact_phone": "+1 512 555 0100",
    }
    assert client.post(edit, data).status_code == 302
    shop.refresh_from_db()
    assert shop.contact_email == "hello@example.com"
    client.logout()
    assert "mailto:hello@example.com" in read(client, shop)


def test_the_team_finds_the_pictures_and_the_sticker_only_while_they_are_on(
    client, shop, shop_owner, org, owner, page_switch
):
    pages = (
        reverse("orgs:dashboard", args=[shop.slug]),
        reverse("orgs:edit", args=[shop.slug]),
    )
    look, sticker = (
        reverse("bizpage:look", args=[shop.slug]),
        reverse("bizpage:sticker", args=[shop.slug]),
    )
    client.force_login(shop_owner)
    for page in pages:
        html = client.get(page).content.decode()
        assert look not in html and sticker not in html
    page_switch(images_enabled=True, sticker_enabled=True)
    for page in pages:
        html = client.get(page).content.decode()
        assert f'href="{look}"' in html and f'href="{sticker}"' in html
    client.force_login(owner)  # a nonprofit's team never sees them
    html = client.get(reverse("orgs:dashboard", args=[org.slug])).content.decode()
    assert "/manage/look/" not in html and "/manage/sticker/" not in html
