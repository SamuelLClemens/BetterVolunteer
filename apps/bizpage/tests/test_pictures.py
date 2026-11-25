"""A business's logo and banner (BZ1; item 163): the team adds, replaces and removes them, everything answers 404 while the switch is off, only owners and admins change anything, and a picture is public only while its business is approved and the switch is on."""

from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.media import services as media
from apps.media.models import Image
from apps.orgs import services as orgs

from .. import pictures


def look(business):
    return reverse("bizpage:look", args=[business.slug])


def add(client, business, name, upload, **extra):
    return client.post(look(business), {"action": name, name: upload, "rights": "on", **extra})


def said(response):
    return " ".join(str(m) for m in get_messages(response.wsgi_request))


def test_everything_answers_404_while_the_switch_is_off(client, shop, shop_owner, upload):
    client.force_login(shop_owner)
    assert client.get(look(shop)).status_code == 404
    assert add(client, shop, "logo", upload()).status_code == 404
    assert pictures.logo_address(shop) == "" and pictures.banner_address(shop) == ""


def test_the_owner_adds_a_logo_and_everyone_fetches_it(
    client, shop, shop_owner, upload, page_switch
):
    page_switch(images_enabled=True)
    client.force_login(shop_owner)
    assert add(client, shop, "logo", upload()).status_code == 302
    shop.refresh_from_db()
    assert shop.logo.kind == "biz_logo" and shop.logo.owner == shop_owner
    address = pictures.logo_address(shop)
    assert address == f"/images/{shop.logo.key}/"
    client.logout()
    response = client.get(address)
    assert response.status_code == 200 and response["Content-Type"] == "image/jpeg"


def test_an_admin_adds_a_banner_too(client, shop, admin_user, upload, page_switch):
    page_switch(images_enabled=True)
    client.force_login(admin_user)
    assert add(client, shop, "banner", upload((1600, 600))).status_code == 302
    shop.refresh_from_db()
    assert shop.banner.kind == "biz_banner"
    assert pictures.banner_address(shop) == f"/images/{shop.banner.key}/"


def test_the_tick_and_a_file_are_both_needed(client, shop, shop_owner, upload, page_switch):
    page_switch(images_enabled=True)
    client.force_login(shop_owner)
    response = client.post(look(shop), {"action": "logo", "logo": upload()})
    assert "Tick the box" in said(response)
    response = client.post(look(shop), {"action": "logo", "rights": "on"})
    assert "Choose a picture first." in said(response)
    shop.refresh_from_db()
    assert shop.logo is None and not Image.objects.filter(kind="biz_logo").exists()


def test_a_file_that_is_not_a_picture_is_refused(client, shop, shop_owner, page_switch):
    page_switch(images_enabled=True)
    client.force_login(shop_owner)
    text = SimpleUploadedFile("p.jpg", b"not a picture at all", content_type="image/jpeg")
    response = add(client, shop, "logo", text)
    assert response.status_code == 302 and said(response)
    shop.refresh_from_db()
    assert shop.logo is None


def test_an_unknown_button_is_a_plain_message_and_never_an_error(
    client, shop, shop_owner, page_switch
):
    page_switch(images_enabled=True)
    client.force_login(shop_owner)
    response = client.post(look(shop), {"action": "nonsense"}, follow=True)
    assert (
        response.status_code == 200 and "Choose what to change first." in response.content.decode()
    )


def test_replacing_a_picture_takes_the_old_one_out_of_use(
    client, shop, shop_owner, upload, page_switch, served
):
    page_switch(images_enabled=True)
    client.force_login(shop_owner)
    add(client, shop, "logo", upload())
    shop.refresh_from_db()
    old = shop.logo.key
    with served():
        add(client, shop, "logo", upload((300, 300)))
    shop.refresh_from_db()
    client.logout()
    assert client.get(f"/images/{old}/").status_code == 404
    assert client.get(pictures.logo_address(shop)).status_code == 200


def test_removing_a_picture_deletes_it(client, shop, shop_owner, upload, page_switch, served):
    page_switch(images_enabled=True)
    client.force_login(shop_owner)
    add(client, shop, "banner", upload())
    shop.refresh_from_db()
    key = shop.banner.key
    with served():
        response = client.post(look(shop), {"action": "remove_banner"})
    assert response.status_code == 302
    shop.refresh_from_db()
    assert shop.banner is None and Image.objects.get(kind="biz_banner").removed is not None
    client.logout()
    assert client.get(f"/images/{key}/").status_code == 404


def test_the_rest_of_the_team_reads_and_changes_nothing(
    client, shop, staff_user, upload, page_switch
):
    page_switch(images_enabled=True)
    client.force_login(staff_user)  # Sam is on the staff
    html = client.get(look(shop)).content.decode()
    assert "Only owners and admins can change these." in html and 'type="file"' not in html
    assert add(client, shop, "logo", upload()).status_code == 403
    shop.refresh_from_db()
    assert shop.logo is None


def test_a_stranger_and_a_visitor_and_a_nonprofit_get_nothing(
    client, shop, org, owner, stranger, upload, page_switch
):
    page_switch(images_enabled=True)
    client.force_login(stranger)
    assert add(client, shop, "logo", upload()).status_code == 404
    client.logout()
    assert client.get(look(shop)).status_code == 302  # sent to log in
    client.force_login(owner)  # Olive runs the nonprofit, which has no such page
    assert client.get(look(org)).status_code == 404


def test_a_pending_business_picture_is_public_only_after_approval(
    client, pending_shop, upload, page_switch
):
    page_switch(images_enabled=True)
    boss = pending_shop.memberships.get(role="owner").user
    client.force_login(boss)
    add(client, pending_shop, "logo", upload())
    pending_shop.refresh_from_db()
    address = f"/images/{pending_shop.logo.key}/"
    assert client.get(address).status_code == 200  # the member who added it
    assert pictures.logo_address(pending_shop) == ""
    client.logout()
    assert client.get(address).status_code == 404
    orgs.review(pending_shop, "approved", None)
    pending_shop.refresh_from_db()
    assert client.get(address).status_code == 200 and pictures.logo_address(pending_shop) == address


def test_switching_off_withdraws_the_pictures_at_once(
    client, shop, shop_owner, upload, page_switch
):
    page_switch(images_enabled=True)
    client.force_login(shop_owner)
    add(client, shop, "logo", upload())
    shop.refresh_from_db()
    address = pictures.logo_address(shop)
    client.logout()
    assert client.get(address).status_code == 200
    page_switch(images_enabled=False)
    assert client.get(address).status_code == 404 and pictures.logo_address(shop) == ""
    client.force_login(shop_owner)
    assert client.get(address).status_code == 200  # the member who added it still sees it


def test_a_picture_no_business_uses_is_not_public(
    client, shop_owner, stranger, upload, page_switch
):
    page_switch(images_enabled=True)
    stray = media.accept(shop_owner, upload(), "biz_logo")
    assert client.get(f"/images/{stray.key}/").status_code == 404
    client.force_login(stranger)
    assert client.get(f"/images/{stray.key}/").status_code == 404


def test_a_picture_of_another_kind_in_the_column_is_not_shown(
    shop, shop_owner, upload, page_switch
):
    page_switch(images_enabled=True)
    shop.banner = media.accept(shop_owner, upload(), "org_cover")  # a nonprofit's kind of banner
    shop.save()
    assert pictures.banner_address(shop) == ""


def test_a_signed_in_member_can_report_a_business_picture(
    client, shop, shop_owner, stranger, upload, page_switch
):
    page_switch(images_enabled=True)
    client.force_login(shop_owner)
    add(client, shop, "logo", upload())
    shop.refresh_from_db()
    client.force_login(stranger)
    assert client.get(reverse("safety:report_image", args=[shop.logo.key])).status_code == 200
