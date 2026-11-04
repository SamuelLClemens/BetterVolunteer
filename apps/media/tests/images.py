"""Test images made on the spot (E1): no real photo and no real person's metadata. Every helper returns the bytes of a file."""

import io
import struct
import zlib

from PIL import Image

GPS_IFD = 0x8825
ORIENTATION = 0x0112


def exif_with_gps(orientation=None):
    """EXIF carrying a camera name, a made-up position (Null Island's neighbour) and, when asked, an orientation."""
    exif = Image.Exif()
    exif[0x010F] = "SyntheticCam"
    exif[GPS_IFD] = {1: "N", 2: (1.0, 2.0, 3.0), 3: "E", 4: (4.0, 5.0, 6.0)}
    if orientation:
        exif[ORIENTATION] = orientation
    return exif


def save(picture, fmt, **options):
    out = io.BytesIO()
    picture.save(out, fmt, **options)
    return out.getvalue()


def jpeg(size=(64, 48), colour=(200, 30, 30), **options):
    return save(Image.new("RGB", size, colour), "JPEG", **options)


def png(size=(64, 48), mode="RGB", colour=(30, 120, 200)):
    return save(Image.new(mode, size, colour), "PNG")


def webp(size=(64, 48), colour=(30, 200, 120)):
    return save(Image.new("RGB", size, colour), "WEBP")


def animated(fmt, frames=3):
    """A file with several frames, as an animated PNG ("PNG") or animated WebP ("WEBP")."""
    colours = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)][:frames]
    pictures = [Image.new("RGB", (40, 40), colour) for colour in colours]
    return save(pictures[0], fmt, save_all=True, append_images=pictures[1:], duration=100, loop=0)


def too_many_pixels():
    """A real PNG of 49 million pixels that is only a few KB: the pixel limit refuses it before it is decoded."""
    return save(Image.new("1", (7000, 7000)), "PNG")


def bomb_header():
    """A PNG header that claims 100,000 x 100,000 pixels and holds no picture."""

    def chunk(kind, body):
        return (
            struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
        )

    header = struct.pack(">IIBBBBB", 100000, 100000, 1, 0, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"\x00"))
        + chunk(b"IEND", b"")
    )


def opened(data):
    """What a stored file really is, read back with Pillow."""
    return Image.open(io.BytesIO(data))
