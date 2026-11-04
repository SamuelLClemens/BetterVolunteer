"""E1b acceptance, who sees the pictures: a public profile's photo and banner to anyone (anonymous included), a private profile's to nobody but its owner (404, staff too), a hidden picture or profile gone for others on the next request, one live picture per kind, the link preview and alt text that follow the same rule, and the report links for a signed-in viewer who is not the owner. Test images are generated."""

import re

import pytest
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from apps.media import services as media
from apps.media.tests import images
from apps.profiles import pictures, services
from apps.profiles.models import Profile
from apps.safety import hide

KEY = re.compile(r"/images/([0-9a-f]{32})/")


def put(user, kind):
    """The member's photo or banner, saved through the real rules (a centred cut of a generated picture)."""
    upload = SimpleUploadedFile("p.png", images.png((600, 400)), "image/png")
    return pictures.set_picture(user, kind, upload, {})


@pytest.fixture
def staff(db, django_user_model):
    return django_user_model.objects.create_user(
        "sam@example.com", display_name="Sam", is_staff=True, is_superuser=True
    )


@pytest.fixture
def viewers(walt, staff):
    """The ways of looking: anonymous, another member, staff."""
    other, boss, nobody = Client(), Client(), Client()
    other.force_login(walt)
    boss.force_login(staff)
    return {"anonymous": nobody, "member": other, "staff": boss}


@pytest.fixture
def vera(volunteer, public_vera):
    """Vera's public profile with a photo and a banner."""
    return volunteer, public_vera, put(volunteer, "photo"), put(volunteer, "banner")


def image_url(image):
    return f"/images/{image.key}/"


def page(profile):
    return f"/en/u/{profile.handle}/"


def test_a_public_profile_shows_its_pictures_to_everyone_and_serves_them(vera, viewers):
    _user, profile, photo, banner = vera
    for name, client in viewers.items():
        html = client.get(page(profile)).content.decode()
        assert image_url(photo) in html and image_url(banner) in html, name
        for image in (photo, banner):
            response = client.get(image_url(image))
            assert response.status_code == 200 and response["Content-Type"] == "image/jpeg", name
            assert response["X-Robots-Tag"] == "noindex, nofollow"


def test_what_the_page_shows_is_exactly_what_the_image_route_serves(vera, viewers, client):
    user, profile, photo, _banner = vera
    client.force_login(user)  # the owner sees both on the page, and may fetch both
    for url in KEY.findall(client.get(page(profile)).content.decode()):
        assert client.get(f"/images/{url}/").status_code == 200
    media.remove(photo)
    for who, viewer in viewers.items():
        assert photo.key not in viewer.get(page(profile)).content.decode(), who


@pytest.mark.parametrize("kind", ["photo", "banner"])
def test_a_private_profiles_picture_is_404_to_everyone_but_its_owner(
    kind, volunteer, viewers, client
):
    image = put(volunteer, kind)
    assert services.profile_for(volunteer).visibility == "private"
    for name, viewer in viewers.items():
        assert viewer.get(image_url(image)).status_code == 404, name
    client.force_login(volunteer)
    assert client.get(image_url(image)).status_code == 200
    html = client.get("/en/profile/").content.decode()
    assert image_url(image) in html  # the owner sees it on their own page
    assert "og:image" not in html and image.key not in re.findall(r"<meta[^>]*>", html).__str__()


def test_switching_to_private_takes_the_pictures_off_the_public_path_at_once(vera, viewers, client):
    user, profile, photo, banner = vera
    assert viewers["anonymous"].get(image_url(photo)).status_code == 200
    client.force_login(user)
    client.post("/en/profile/visibility/", {"visibility": "private"})
    for name, viewer in viewers.items():
        assert viewer.get(image_url(photo)).status_code == 404, name
        assert viewer.get(image_url(banner)).status_code == 404, name
        assert viewer.get(page(profile)).status_code == 404, name
    assert client.get(image_url(photo)).status_code == 200  # still the owner's


def test_a_picture_no_profile_uses_is_nobodys_but_its_owners(public_vera, volunteer, viewers):
    stray = media.accept(volunteer, ContentFile(images.jpeg((300, 300))), "photo")
    for viewer in viewers.values():
        assert viewer.get(image_url(stray)).status_code == 404
    mixed = media.accept(volunteer, ContentFile(images.jpeg((300, 300))), "avatar")  # no rule
    assert viewers["member"].get(image_url(mixed)).status_code == 404


def test_replacing_leaves_one_live_picture_and_the_old_address_is_gone(vera, viewers, settle):
    user, profile, photo, _banner = vera
    with settle():
        new = put(user, "photo")
    live = [i for i in user.images.filter(kind="photo", removed__isnull=True)]
    assert live == [new] and Profile.objects.get(pk=profile.pk).photo == new
    assert viewers["anonymous"].get(image_url(photo)).status_code == 404
    assert viewers["anonymous"].get(image_url(new)).status_code == 200


def test_a_hidden_picture_or_profile_is_gone_for_others_even_when_public(
    vera, viewers, staff, client
):
    user, profile, photo, banner = vera
    hide.set_hidden(photo, True, "offensive", staff)
    for name, viewer in viewers.items():
        assert viewer.get(image_url(photo)).status_code == 404, name
        html = viewer.get(page(profile)).content.decode()
        assert photo.key not in html and image_url(banner) in html, name  # the banner stays
    assert pictures.public_photo(Profile.objects.get(pk=profile.pk)) is None
    client.force_login(user)
    mine = client.get("/en/profile/").content.decode()
    assert image_url(photo) in mine and "Your photo is hidden from others" in mine  # E3a's notice
    assert client.get(image_url(photo)).status_code == 200
    hide.set_hidden(photo, False, "mistake", staff)
    assert viewers["member"].get(image_url(photo)).status_code == 200
    hide.set_hidden(Profile.objects.get(pk=profile.pk), True, "offensive", staff)
    for name, viewer in viewers.items():
        assert viewer.get(image_url(photo)).status_code == 404, name
        assert viewer.get(image_url(banner)).status_code == 404, name
        assert viewer.get(page(profile)).status_code == 404, name


def og(html, prop):
    found = re.search(rf'<meta property="{re.escape(prop)}" content="([^"]*)"', html)
    return found.group(1) if found else None


def test_the_link_preview_uses_the_photo_only_while_it_is_public(vera, viewers, staff):
    user, profile, photo, _banner = vera
    html = viewers["anonymous"].get(page(profile)).content.decode()
    assert og(html, "og:image") == f"http://testserver{image_url(photo)}"  # https behind the proxy
    assert og(html, "og:image:alt") == "Vera"
    assert og(html, "og:image:width") is None and og(html, "og:image:height") is None
    hide.set_hidden(photo, True, "offensive", staff)
    html = viewers["anonymous"].get(page(profile)).content.decode()
    assert og(html, "og:image") == "http://testserver/static/core/img/logo-interim.png"
    assert (
        og(html, "og:image:width") == "200" and og(html, "og:image:alt") == "Better Volunteer logo"
    )
    assert photo.key not in html
    owner = Client()
    owner.force_login(user)  # the owner opening the public address sees the same tags as anyone
    assert photo.key not in "".join(
        re.findall(r"<meta[^>]*>", owner.get(page(profile)).content.decode())
    )


def test_no_tag_names_a_private_profiles_picture_and_a_logo_is_used_without_one(
    volunteer, public_vera, viewers
):
    html = viewers["member"].get(page(public_vera)).content.decode()
    assert og(html, "og:image") == "http://testserver/static/core/img/logo-interim.png"
    image = put(volunteer, "photo")
    services.set_visibility(volunteer, "private")
    assert viewers["member"].get(page(public_vera)).status_code == 404
    owner = Client()
    owner.force_login(volunteer)
    html = owner.get(page(public_vera)).content.decode()
    assert "og:image" not in html and "og:title" not in html  # a private page carries no tags
    assert image.key not in "".join(re.findall(r"<(?:meta|link)[^>]*>", html))


def test_alt_text_names_the_member_only_as_the_page_does_and_the_banner_is_decoration(
    vera, viewers
):
    _user, profile, photo, banner = vera
    html = viewers["anonymous"].get(page(profile)).content.decode()
    assert re.search(
        rf'<img class="profile-avatar profile-photo" src="{image_url(photo)}"[^>]* alt="Vera"', html
    )
    assert re.search(rf'<img class="profile-banner" src="{image_url(banner)}"[^>]* alt=""', html)
    assert "vera@example.com" not in html and "@example.com" not in html
    for tag in re.findall(r"<img[^>]*profile-(?:photo|banner)[^>]*>", html):
        assert (
            'width="' in tag and 'height="' in tag
        )  # the boxes are reserved before the picture loads


def test_a_nameless_member_gets_a_plain_alt_never_an_email(django_user_model, viewers):
    person = django_user_model.objects.create_user("quiet@example.com", display_name="")
    services.set_visibility(person, "public")
    photo = put(person, "photo")
    html = viewers["anonymous"].get(page(services.profile_for(person))).content.decode()
    assert f'src="{image_url(photo)}"' in html and 'alt="Profile photo"' in html
    assert "quiet@example.com" not in html


def test_the_report_links_are_for_a_signed_in_viewer_who_is_not_the_owner(
    vera, viewers, client, staff
):
    user, profile, photo, banner = vera
    member = viewers["member"].get(page(profile)).content.decode()
    assert f'href="/en/report/image/{photo.key}/"' in member and "Report this photo" in member
    assert f'href="/en/report/image/{banner.key}/"' in member and "Report this banner" in member
    assert "Report this profile" in member
    assert viewers["member"].get(f"/en/report/image/{photo.key}/").status_code == 200
    visitor = viewers["anonymous"].get(page(profile)).content.decode()
    assert "Report this photo" not in visitor and "Report this banner" not in visitor
    client.force_login(user)
    own = client.get(page(profile)).content.decode()
    assert "Report this photo" not in own and "Report this banner" not in own
    hide.set_hidden(photo, True, "offensive", staff)
    again = viewers["member"].get(page(profile)).content.decode()
    assert "Report this photo" not in again and "Report this banner" in again
