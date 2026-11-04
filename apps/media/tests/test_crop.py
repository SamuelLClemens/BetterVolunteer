"""E1b acceptance, the crop step: the member's rectangle is checked and the server cuts the decoded pixels itself (exact ratio, never enlarged, the pixel limits and the one-at-a-time lock still apply), the centre is used without a rectangle, hostile numbers are refused with a plain message, and no request body over 11 MB is read."""

import io

import pytest
from django.core.files.base import ContentFile
from django.test import RequestFactory
from PIL import Image

from apps.media import crop, encode, services
from apps.media.encode import ImageError
from apps.media.middleware import MAX_BODY, BodyLimitMiddleware
from apps.media.tests import images

PHOTO = crop.Spec(1, 1, 640)
BANNER = crop.Spec(3, 1, 1500)


def two_tone(size=(400, 200)):
    """Left half red, right half blue: where a crop landed shows in its colours."""
    picture = Image.new("RGB", size, (220, 20, 20))
    picture.paste((20, 20, 220), (size[0] // 2, 0, size[0], size[1]))
    return picture


def reencoded(picture, spec, box=None):
    data = images.save(picture, "PNG")
    return images.opened(encode.reencode(data, crop.Crop(spec, box)))


def test_no_rectangle_means_the_centre_and_a_rectangle_means_that_area():
    assert crop.from_post({}, PHOTO) == crop.Crop(PHOTO)
    blank = {"crop_x": "", "crop_y": " ", "crop_w": "", "crop_h": ""}
    assert crop.from_post(blank, PHOTO).box is None
    asked = {"crop_x": "0.5", "crop_y": "0", "crop_w": "0.5", "crop_h": "1"}
    assert crop.from_post(asked, PHOTO).box == (0.5, 0.0, 0.5, 1.0)


@pytest.mark.parametrize(
    "x, y, w, h",
    [
        ("-0.1", "0", "0.5", "1"),  # negative
        ("0", "-1", "0.5", "1"),
        ("0", "0", "0", "1"),  # empty
        ("0", "0", "0.5", "0"),
        ("0", "0", "-0.5", "1"),
        ("0", "0", "2", "1"),  # outside the picture
        ("0.9", "0", "0.5", "1"),  # reaches past the right edge
        ("0", "0.9", "0.5", "0.5"),  # reaches past the bottom edge
        ("1e308", "0", "0.5", "1"),  # huge
        ("0", "0", "1e999", "1"),  # beyond any float: infinity
        ("nan", "0", "0.5", "1"),
        ("inf", "0", "0.5", "1"),
        ("abc", "0", "0.5", "1"),  # not a number
        ("0", "0", "0.5", "<script>"),
        ("0", "0", "0.5", "1" + "0" * 40),  # far too long to be a number we wrote
    ],
)
def test_a_hostile_rectangle_is_refused_with_a_plain_message(x, y, w, h):
    post = {"crop_x": x, "crop_y": y, "crop_w": w, "crop_h": h}
    with pytest.raises(ImageError) as caught:
        crop.from_post(post, PHOTO)
    assert "could not be used" in str(caught.value) and x not in str(caught.value)


def test_half_a_rectangle_is_refused():
    with pytest.raises(ImageError):
        crop.from_post({"crop_x": "0.2"}, PHOTO)


def test_a_rectangle_that_overshoots_by_rounding_is_cut_back_not_refused():
    box = crop.from_post({"crop_x": "0.5", "crop_y": "0", "crop_w": "0.5004", "crop_h": "1"}, PHOTO)
    assert box.box == (0.5, 0.0, 0.5, 1.0)


def test_the_centre_is_cut_to_exactly_the_ratio():
    photo = reencoded(two_tone((400, 200)), PHOTO)
    assert photo.size == (200, 200)
    assert photo.getpixel((5, 100))[0] > 150  # the left edge is still red: the cut is centred
    assert photo.getpixel((194, 100))[2] > 150  # and the right edge is blue
    banner = reencoded(two_tone((400, 200)), BANNER)
    assert banner.size == (400, 133)  # 3 : 1 to the pixel (400 wide, 133 tall)


def test_a_chosen_area_is_cut_from_that_area():
    right = reencoded(two_tone(), PHOTO, (0.5, 0.0, 0.5, 1.0))
    assert right.size == (200, 200)
    assert right.getpixel((100, 100))[2] > 150 and right.getpixel((100, 100))[0] < 80  # all blue


def test_a_rectangle_of_the_wrong_shape_is_refused_and_one_a_hair_off_is_trimmed():
    with pytest.raises(ImageError) as caught:
        reencoded(two_tone(), PHOTO, (0.0, 0.0, 1.0, 1.0))  # 400 x 200 is not square
    assert "right shape" in str(caught.value)
    close = reencoded(two_tone(), PHOTO, (0.5, 0.0, 0.5, 0.99))  # 200 x 198: within 3 per cent
    assert close.size[0] == close.size[1]


def test_a_picture_is_never_made_larger_and_a_wide_one_is_made_smaller():
    small = reencoded(two_tone((300, 300)), PHOTO)
    assert small.size == (300, 300)
    big = reencoded(Image.new("RGB", (2000, 1500), (10, 200, 10)), PHOTO)
    assert big.size == (640, 640)
    banner = reencoded(Image.new("RGB", (2000, 1500), (10, 200, 10)), BANNER)
    assert banner.size == (1500, 500)


def test_a_picture_too_small_to_use_is_refused():
    with pytest.raises(ImageError) as caught:
        reencoded(Image.new("RGB", (64, 48), (1, 2, 3)), PHOTO)
    assert "too small" in str(caught.value)
    with pytest.raises(ImageError):
        reencoded(two_tone((900, 200)), BANNER, (0.0, 0.0, 0.3, 0.9))  # 270 x 180 is not 3 : 1
    with pytest.raises(ImageError):
        reencoded(Image.new("RGB", (240, 240)), BANNER)  # a 3 : 1 cut of it is 240 x 80


def test_the_crop_runs_on_upright_pixels_inside_the_same_lock_and_limits():
    seen = []

    class Watcher(crop.Crop):
        def apply(self, picture):
            seen.append(encode._one_at_a_time.acquire(blocking=False))  # False: the lock is held
            return super().apply(picture)

    sideways = images.save(two_tone((400, 200)), "JPEG", exif=images.exif_with_gps(6))
    result = images.opened(encode.reencode(sideways, Watcher(PHOTO)))
    assert seen == [False]
    assert result.size == (200, 200) and "exif" not in result.info  # turned upright first; GPS gone
    with pytest.raises(ImageError) as caught:  # the pixel limit still comes first
        encode.reencode(images.too_many_pixels(), Watcher(PHOTO))
    assert "too many pixels" in str(caught.value) and seen == [False]  # never reached the crop
    with pytest.raises(ImageError):
        encode.reencode(images.bomb_header(), Watcher(PHOTO))


def test_accept_takes_the_crop_and_stores_only_the_cut(owner, storage):
    image = services.accept(
        owner, ContentFile(images.png((400, 200))), "photo", crop=crop.Crop(PHOTO)
    )
    with services.open(image) as handle:
        stored = images.opened(handle.read())
    assert stored.size == (200, 200) and image.size > 0
    with pytest.raises(ImageError):
        services.accept(owner, ContentFile(images.png((50, 50))), "photo", crop=crop.Crop(PHOTO))


def test_a_body_far_larger_than_any_upload_is_refused_before_it_is_read():
    reached = []

    def view(request):
        reached.append(request.path)
        return io.BytesIO()

    guard = BodyLimitMiddleware(view)
    factory = RequestFactory()
    big = factory.post("/en/profile/photo/", data=b"", content_type="multipart/form-data")
    big.META["CONTENT_LENGTH"] = str(MAX_BODY + 1)
    assert guard(big).status_code == 413 and not reached
    fine = factory.post("/en/profile/photo/", data=b"", content_type="multipart/form-data")
    fine.META["CONTENT_LENGTH"] = str(MAX_BODY)
    guard(fine)
    odd = factory.post("/x/", data=b"", content_type="multipart/form-data")
    odd.META["CONTENT_LENGTH"] = "not a number"
    guard(odd)
    assert reached == ["/en/profile/photo/", "/x/"]
