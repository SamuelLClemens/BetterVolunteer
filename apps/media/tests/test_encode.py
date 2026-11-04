"""E1 acceptance: the encoder reads at most 10 MB, trusts only the bytes, refuses pixel bombs and returns one clean JPEG with no metadata."""

import io

import pytest

from apps.media import encode
from apps.media.tests import images

JPEG_START = b"\xff\xd8\xff"


def refused(data):
    with pytest.raises(encode.ImageError) as error:
        encode.reencode(data)
    return str(error.value)


def test_gps_exif_is_gone():
    original = images.jpeg(exif=images.exif_with_gps(), comment=b"private note 4711")
    assert images.opened(original).getexif().get_ifd(images.GPS_IFD), "the test file must carry GPS"
    kept = encode.reencode(original)
    result = images.opened(kept)
    assert result.format == "JPEG"
    assert not result.getexif()
    assert not result.getexif().get_ifd(images.GPS_IFD)
    assert b"Exif" not in kept
    assert b"SyntheticCam" not in kept
    assert b"private note 4711" not in kept
    assert "comment" not in result.info
    assert "icc_profile" not in result.info


def test_orientation_is_applied_before_the_tag_is_dropped():
    wide = images.jpeg(size=(80, 40), exif=images.exif_with_gps(orientation=6))
    assert images.opened(encode.reencode(wide)).size == (40, 80)


def test_a_pdf_named_jpg_is_refused():
    pdf = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
    assert "JPEG, PNG or WebP" in refused(
        pdf
    )  # the file name never reaches the encoder: only bytes do


@pytest.mark.parametrize(
    "data",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b"GIF89a\x01\x00\x01\x00\x00\x00\x00;",
        b"BM" + b"\x00" * 60,
        b"MM\x00*" + b"\x00" * 60,
        b"",
    ],
)
def test_other_types_are_refused(data):
    assert "JPEG, PNG or WebP" in refused(data)


def test_an_eleven_megabyte_file_is_refused():
    big = io.BytesIO(JPEG_START + b"0" * (11 * 1024 * 1024))
    with pytest.raises(encode.ImageError, match="10 MB"):
        encode.read(big)


def test_the_limit_is_enforced_while_reading_not_after():
    class Endless:
        """A stream that never ends: reading it whole would hang or exhaust memory."""

        def __init__(self):
            self.taken = 0

        def read(self, n=-1):
            assert n > 0, "an unbounded read would swallow the stream"
            self.taken += n
            return b"\xff" * n

    stream = Endless()
    with pytest.raises(encode.ImageError, match="10 MB"):
        encode.read(stream)
    assert stream.taken == encode.MAX_BYTES + 1


def test_exactly_ten_megabytes_is_read():
    assert len(encode.read(io.BytesIO(b"x" * encode.MAX_BYTES))) == encode.MAX_BYTES


@pytest.mark.filterwarnings(
    "ignore::PIL.Image.DecompressionBombWarning"
)  # Pillow itself warns above its own limit
def test_a_file_with_too_many_pixels_is_refused_before_it_is_decoded(monkeypatch):
    data = images.too_many_pixels()  # made first: building it decodes too
    decoded = []
    real = encode.Image.Image.load
    monkeypatch.setattr(
        encode.Image.Image, "load", lambda self, *a: decoded.append(1) or real(self, *a)
    )
    assert "too many pixels" in refused(data)
    assert not decoded, "the pixel limit must act on the header, before any decoding"


def test_a_header_claiming_ten_billion_pixels_is_refused():
    assert "too many pixels" in refused(images.bomb_header())


@pytest.mark.parametrize("fmt", ["PNG", "WEBP"])
def test_an_animated_file_is_flattened_to_one_frame(fmt):
    original = images.animated(fmt)
    assert getattr(images.opened(original), "n_frames", 1) == 3
    result = images.opened(encode.reencode(original))
    assert result.format == "JPEG"
    assert getattr(result, "n_frames", 1) == 1
    assert result.getpixel((20, 20))[0] > 200  # the first frame was red


def test_a_large_picture_is_scaled_down_and_a_small_one_is_not_scaled_up():
    assert images.opened(encode.reencode(images.png(size=(3000, 1500)))).size == (2048, 1024)
    assert images.opened(encode.reencode(images.jpeg(size=(30, 20)))).size == (30, 20)


def test_png_and_webp_are_accepted_and_come_back_as_jpeg():
    for data in (images.png(), images.webp()):
        assert images.opened(encode.reencode(data)).format == "JPEG"


def test_a_see_through_png_is_laid_on_white():
    flat = images.opened(encode.reencode(images.png(mode="RGBA", colour=(0, 0, 0, 0))))
    assert min(flat.getpixel((5, 5))) > 240


def test_a_damaged_file_gives_a_plain_message_that_does_not_echo_it():
    damaged = JPEG_START + b"\xe0 SECRET-CONTENT-4711 not a picture"
    message = refused(damaged)
    assert "could not read" in message
    assert "SECRET-CONTENT-4711" not in message


def test_a_png_that_says_it_is_a_jpeg_is_read_as_what_its_bytes_say():
    assert encode.sniff(images.png()) == "PNG"
    assert encode.sniff(images.jpeg()) == "JPEG"
    assert encode.sniff(images.webp()) == "WEBP"


def test_a_plain_jpeg_may_have_more_pixels_than_other_types():
    """A 9.4 MP phone photo is read; the same size as a PNG is not (a JPEG is decoded smaller, so it costs less memory)."""
    assert images.opened(encode.reencode(images.jpeg(size=(3600, 2600)))).size == (2048, 1479)
    assert "too many pixels" in refused(images.png(size=(3600, 2600)))
