"""E1b acceptance, the owner's side: add, crop, replace and remove the photo and the banner on the crop pages; refusals with a plain message and no change; hostile rectangles; the policy of the crop page alone; and everything off where image storage is off. Test images are generated, never real photos."""

import re

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image as Pil

from apps.media import services as media
from apps.media.models import Image
from apps.media.tests import images
from apps.profiles import pictures, services
from apps.profiles.models import Profile

ME, PHOTO, BANNER = "/en/profile/", "/en/profile/photo/", "/en/profile/banner/"


def two_tone(size=(400, 200)):
    picture = Pil.new("RGB", size, (220, 20, 20))
    picture.paste((20, 20, 220), (size[0] // 2, 0, size[0], size[1]))
    return images.save(picture, "PNG")


def upload(data=None, name="me.png", kind="image/png"):
    return SimpleUploadedFile(name, two_tone() if data is None else data, kind)


def send(client, url, file=None, **crop):
    fields = {"crop_x": "", "crop_y": "", "crop_w": "", "crop_h": ""} | crop
    return client.post(url, {"picture": file or upload(), **fields})


def stored(profile, kind):
    with media.open(getattr(Profile.objects.get(pk=profile.pk), kind)) as handle:
        return images.opened(handle.read())


@pytest.fixture
def member(client, volunteer):
    client.force_login(volunteer)
    return volunteer


def live(user, kind):
    return Image.objects.filter(owner=user, kind=kind, removed__isnull=True)


def test_adding_a_photo_without_javascript_cuts_the_middle(client, member):
    response = send(client, PHOTO)
    assert response.status_code == 302 and response["Location"] == ME
    profile = services.profile_for(member)
    assert profile.photo.kind == "photo" and profile.banner is None
    picture = stored(profile, "photo")
    assert picture.size == (200, 200) and "exif" not in picture.info
    assert picture.getpixel((5, 100))[0] > 150 and picture.getpixel((194, 100))[2] > 150
    assert "Your picture was saved." in client.get(ME).content.decode()


def test_a_chosen_area_is_what_is_kept(client, member):
    send(client, PHOTO, crop_x="0.5", crop_y="0", crop_w="0.5", crop_h="1")
    picture = stored(services.profile_for(member), "photo")
    assert picture.size == (200, 200) and picture.getpixel((100, 100))[2] > 150  # the blue half
    assert picture.getpixel((10, 10))[0] < 80  # none of the red half


def test_adding_a_banner_keeps_three_to_one(client, member):
    big = images.save(Pil.new("RGB", (900, 600), (30, 140, 90)), "JPEG")
    assert (
        send(
            client,
            BANNER,
            upload(big, "b.jpg", "image/jpeg"),
            crop_x="0",
            crop_y="0.25",
            crop_w="1",
            crop_h="0.5",
        ).status_code
        == 302
    )
    banner = stored(services.profile_for(member), "banner")
    assert banner.size == (900, 300)
    assert live(member, "banner").count() == 1 and live(member, "photo").count() == 0


def test_replacing_saves_the_new_one_then_removes_the_old_so_one_is_live(client, member, settle):
    send(client, PHOTO)
    first = services.profile_for(member).photo
    with settle():
        send(client, PHOTO, upload(two_tone((300, 300))))
    now = services.profile_for(member).photo
    assert now.pk != first.pk and list(live(member, "photo")) == [now]
    first.refresh_from_db()
    assert first.removed is not None and first.key == ""  # the file went when the change was saved
    assert (
        Image.objects.filter(owner=member, kind="photo").count() == 2
    )  # the old row stays as the record


def test_removing_brings_the_initials_back(client, member, settle):
    send(client, PHOTO)
    send(client, BANNER)
    html = client.get(ME).content.decode()
    assert 'class="profile-avatar profile-photo"' in html and 'class="profile-banner"' in html
    with settle():
        assert client.post("/en/profile/photo/remove/").status_code == 302
    profile = services.profile_for(member)
    assert profile.photo is None and profile.banner is not None  # the banner stays
    assert not live(member, "photo").exists() and live(member, "banner").exists()
    html = client.get(ME).content.decode()
    assert "profile-photo" not in html and ">V<" in html.replace(" ", "")  # Vera's initial
    with settle():
        client.post("/en/profile/banner/remove/")
    assert services.profile_for(member).banner is None
    assert client.post("/en/profile/banner/remove/").status_code == 302  # nothing left: no error


@pytest.mark.parametrize(
    "data, words",
    [
        (b"%PDF-1.4 not a picture", "Use a JPEG, PNG or WebP"),
        (b"\xff\xd8\xff" + b"0" * 64, "could not read"),
        (b"\xff\xd8\xff" + b"0" * (10 * 1024 * 1024), "larger than 10 MB"),
        (images.too_many_pixels(), "too many pixels"),
        (images.png((64, 48)), "too small"),
    ],
    ids=["pdf", "damaged-jpeg", "over-10-mb", "too-many-pixels", "too-small"],
)
def test_a_file_we_refuse_says_why_and_changes_nothing(client, member, data, words):
    send(client, PHOTO)
    kept = services.profile_for(member).photo
    response = send(client, PHOTO, upload(data, "x.jpg", "image/jpeg"))
    assert response.status_code == 400 and words in response.content.decode()
    assert services.profile_for(member).photo == kept and live(member, "photo").count() == 1
    page = re.sub(r'name="csrfmiddlewaretoken" value="[^"]*"', "", response.content.decode())
    assert (
        "xff" not in page
    )  # the file is never quoted (a random CSRF token may hold "xff", so it is cut first)


def test_no_file_at_all_asks_for_one(client, member):
    response = client.post(PHOTO, {"crop_x": "", "crop_y": "", "crop_w": "", "crop_h": ""})
    assert response.status_code == 400 and "Choose a picture first." in response.content.decode()


HOSTILE = [
    {"crop_x": "-0.2", "crop_y": "0", "crop_w": "0.5", "crop_h": "1"},
    {"crop_x": "0", "crop_y": "0", "crop_w": "0", "crop_h": "0"},
    {"crop_x": "0.8", "crop_y": "0", "crop_w": "0.5", "crop_h": "1"},
    {"crop_x": "1e308", "crop_y": "1e308", "crop_w": "1e308", "crop_h": "1e308"},
    {"crop_x": "nan", "crop_y": "nan", "crop_w": "nan", "crop_h": "nan"},
    {"crop_x": "abc", "crop_y": "0", "crop_w": "0.5", "crop_h": "1"},
    {"crop_x": "0.1"},  # the rest missing
    {"crop_x": "0", "crop_y": "0", "crop_w": "1", "crop_h": "1"},  # not square on 400 x 200
    {"crop_x": "0", "crop_y": "0", "crop_w": "0.05", "crop_h": "0.1"},  # square but tiny
]


@pytest.mark.parametrize("crop", HOSTILE)
def test_a_hostile_rectangle_is_refused_without_a_crash_and_changes_nothing(client, member, crop):
    response = send(client, PHOTO, **crop)
    assert response.status_code == 400
    assert (
        "Choose it again" in response.content.decode() or "too small" in response.content.decode()
    )
    assert services.profile_for(member).photo is None and not Image.objects.exists()


def test_signing_in_is_needed_and_the_pages_are_per_member(client, volunteer, walt):
    for url in (PHOTO, BANNER, "/en/profile/photo/remove/"):
        response = client.get(url) if "remove" not in url else client.post(url)
        assert response.status_code == 302 and response["Location"].startswith("/en/login/")
    client.force_login(walt)
    send(client, PHOTO)
    assert services.profile_for(walt).photo and services.profile_for(volunteer).photo is None
    assert client.get("/en/profile/photo/remove/").status_code == 405  # POST only


def test_a_body_over_the_limit_is_refused_before_it_is_read(client, member):
    big = SimpleUploadedFile("big.jpg", b"\xff\xd8\xff" + b"0" * (12 * 1024 * 1024), "image/jpeg")
    assert send(client, PHOTO, big).status_code == 413
    assert not Image.objects.exists()


def test_the_account_and_its_pictures_go_together(client, member, settle):
    send(client, PHOTO)
    send(client, BANNER)
    with settle():
        member.delete()
    assert not Image.objects.exists() and not Profile.objects.exists()


def test_the_crop_page_alone_may_show_a_picture_just_chosen(client, member):
    on_crop = client.get(PHOTO)
    assert on_crop.status_code == 200 and b"profiles/crop.js" in on_crop.content
    policy = on_crop["Content-Security-Policy"]
    assert "img-src 'self' data: blob:" in policy and "script-src 'self'" in policy
    assert "blob:" not in policy.replace("img-src 'self' data: blob:", "")  # nowhere else
    for url in (ME, BANNER.replace("banner", "visibility")):
        other = client.get(url, follow=True)["Content-Security-Policy"]
        assert "blob:" not in other and "img-src 'self' data:" in other
    assert "blob:" in client.get(BANNER)["Content-Security-Policy"]


def test_the_crop_page_tells_the_member_what_we_keep_and_drop(client, member):
    html = client.get(PHOTO).content.decode()
    for words in (
        "rebuilt from the pixels",
        "location, the camera and the time",
        "your original is never stored",
        "deleted. A copy we could recover stays in our private storage for 7 days",
        "public only if your profile is public",
        "report it to our team",
    ):
        assert words in html
    assert (
        'name="crop_x"' in html and "multipart/form-data" in html and "csrfmiddlewaretoken" in html
    )
    assert "data-crop" in html and "<style" not in html and " style=" not in html  # strict policy
    assert 'data-max-bytes="10485760"' in html and 'data-ratio-w="1"' in html
    assert 'data-too-big="This file is larger than 10 MB. Choose a smaller picture."' in html
    assert 'src="/static/profiles/crop.js"' in html and "<script>" not in html  # no inline script


def test_the_owner_section_names_the_next_step_and_has_labelled_actions(client, member):
    html = client.get(ME).content.decode()
    assert "Photo and banner" in html and "Add a photo" in html and "Add a banner" in html
    assert 'href="/en/profile/photo/"' in html and "Remove the photo" not in html
    send(client, PHOTO)
    html = client.get(ME).content.decode()
    assert "Replace the photo" in html and "Remove the photo" in html
    assert 'action="/en/profile/photo/remove/"' in html


def test_everything_is_off_where_image_storage_is_off(client, member, public_vera, settings):
    send(client, PHOTO)
    settings.STORAGES = {k: v for k, v in settings.STORAGES.items() if k != "images"}
    assert not pictures.enabled()
    for url in (PHOTO, BANNER):
        assert client.get(url).status_code == 404 and send(client, url).status_code == 404
    assert client.post("/en/profile/photo/remove/").status_code == 404
    html = client.get(ME).content.decode()
    assert "Photo and banner" not in html and "/profile/photo/" not in html
    assert "profile-photo" not in html and "/images/" not in html
    page = client.get(f"/en/u/{public_vera.handle}/").content.decode()
    assert (
        "/images/" not in page and "Report this photo" not in page and "profile-banner" not in page
    )
    assert 'content="http://testserver/static/core/img/logo-interim.png"' in page
