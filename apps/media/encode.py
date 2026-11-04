"""Reads an upload safely and re-encodes it (E1): size limit while reading, type from the bytes, pixel limit before decoding, one frame, no metadata. Touches no storage and no database."""

import io
import logging
import threading

from django.utils.translation import gettext as _
from PIL import Image, ImageOps

log = logging.getLogger(__name__)

MAX_BYTES = 10 * 1024 * 1024  # what we read from an upload, at most
MAX_SIDE = 2048  # the long side of what we keep, in pixels
MAX_PIXELS = 8_000_000  # PNG, WebP and any JPEG that is not plain RGB or grey: about 2800 x 2800. A WebP with transparency at this size peaked near 250 MB while decoding (measured 2026-11-04), on a server with 512 MiB
MAX_JPEG_PIXELS = 40_000_000  # a plain JPEG (RGB or grey) is decoded smaller when it can be: a 40 MP panorama peaked near 270 MB, a 12 MP phone photo is far below
QUALITY = 85
CHUNK = 64 * 1024
# Decoding is the memory-hungry step (the server has 512 MiB and four threads): one picture per process at a time.
_one_at_a_time = threading.Semaphore(1)
Image.MAX_IMAGE_PIXELS = MAX_JPEG_PIXELS  # Pillow's own guard (a warning above it, an error at twice it) matches our highest limit


class ImageError(Exception):
    """An image the rules refuse. The message is meant for the person and never quotes the file."""


def read(upload):
    """The upload's bytes. At most MAX_BYTES + 1 are ever read, so an endless or oversized stream never sits in memory."""
    size = getattr(upload, "size", None)
    if size is not None and size > MAX_BYTES:
        raise ImageError(_("The file is larger than 10 MB. Choose a smaller photo."))
    chunks, total = [], 0
    while total <= MAX_BYTES:
        chunk = upload.read(min(CHUNK, MAX_BYTES + 1 - total))
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
    if total > MAX_BYTES:
        raise ImageError(_("The file is larger than 10 MB. Choose a smaller photo."))
    return b"".join(chunks)


def sniff(head):
    """The format the first bytes say ("JPEG", "PNG" or "WEBP"), or None. The file name and the browser's word decide nothing."""
    if head.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "WEBP"
    return None


def _decode(data, fmt):
    """The first frame as upright RGB pixels no longer than MAX_SIDE, built from pixel data alone (EXIF, GPS, colour profile, comments and extra frames are not copied). The picture is made small before anything is copied, so memory stays near the size of one decoded image."""
    with Image.open(io.BytesIO(data), formats=[fmt]) as source:  # reads the header only
        width, height = source.size
        cheap = fmt == "JPEG" and source.mode in (
            "RGB",
            "L",
        )  # decoded at a fraction of its size (`draft`)
        if not (width > 0 and height > 0) or width * height > (
            MAX_JPEG_PIXELS if cheap else MAX_PIXELS
        ):
            raise ImageError(_("This image has too many pixels. Choose a smaller photo."))
        if fmt == "JPEG":
            source.draft(
                "RGB", (MAX_SIDE, MAX_SIDE)
            )  # decode at 1/2, 1/4 or 1/8 size when that is enough
        source.load()  # the first frame only; an animated PNG or WebP is never stepped through
        see_through = source.mode in ("LA", "PA", "RGBA") or "transparency" in source.info
        wanted = "RGBA" if see_through else "RGB"
        picture = source if source.mode == wanted else source.convert(wanted)
        picture.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS, reducing_gap=3.0)
        picture = ImageOps.exif_transpose(
            picture
        )  # now small: the orientation tag is applied, then dropped with the rest
    if see_through:
        page = Image.new("RGB", picture.size, (255, 255, 255))
        page.paste(picture, mask=picture.getchannel("A"))
        picture = page
    return Image.frombytes("RGB", picture.size, picture.tobytes())


def reencode(data, crop=None):
    """A fresh JPEG (at most MAX_SIDE on the long side) made from an upload's bytes, or `ImageError`. A `crop.Crop` (E1b) cuts the decoded pixels to a ratio inside the same lock, so the pixel and memory limits above hold for it too."""
    fmt = sniff(data[:12])
    if fmt is None:
        raise ImageError(_("Use a JPEG, PNG or WebP photo."))
    try:
        with _one_at_a_time:
            clean = _decode(data, fmt)
            if crop is not None:
                clean = crop.apply(clean)
        out = io.BytesIO()
        clean.save(out, "JPEG", quality=QUALITY, optimize=True, progressive=True)
    except ImageError:
        raise
    except Image.DecompressionBombError:
        raise ImageError(_("This image has too many pixels. Choose a smaller photo.")) from None
    except Exception as error:  # noqa: BLE001  (a damaged file can fail in many ways; the person is told one thing and the log gets only the kind)
        log.warning("image refused: %s", type(error).__name__)
        raise ImageError(_("We could not read this image. Choose a different photo.")) from None
    return out.getvalue()
