"""Cuts a decoded picture to a ratio (E1b), on the server and on pixels only: the member's rectangle is a request, checked here (finite, inside the picture, positive, the right shape) and never trusted as drawn. Runs inside `encode.reencode`, after the decode and under its one-at-a-time rule, so it adds no second decode path and no memory beyond a copy of one picture of at most 2048 px."""

import math
from dataclasses import dataclass

from django.utils.translation import gettext as _
from PIL import Image

from .encode import ImageError

FIELDS = (
    "crop_x",
    "crop_y",
    "crop_w",
    "crop_h",
)  # the rectangle as fractions of the upright picture: left, top, width, height
TOLERANCE = 0.03  # how far the drawn rectangle's shape may be from the wanted ratio
SLACK = 0.001  # rounding in the browser: a rectangle may overshoot the picture by this much and is cut back
MIN_SIDE = 100  # pixels: the shorter side of the result (a smaller picture is refused, nothing is made larger)
MAX_TEXT = 24  # characters of one field


@dataclass(frozen=True)
class Spec:
    """What a kind of image is cut to: the ratio (width : height) and the widest it is kept (never enlarged)."""

    ratio_w: int
    ratio_h: int
    max_width: int


@dataclass(frozen=True)
class Crop:
    """A spec and where to cut: `box` is (left, top, width, height) as fractions, or None for the centre."""

    spec: Spec
    box: tuple | None = None

    def apply(self, picture):
        """A new picture of exactly the spec's ratio (to the pixel), at most `max_width` wide; `ImageError` when the rectangle or the picture does not allow it."""
        width, height = picture.size
        spec = self.spec
        left, top, cut_w, cut_h = _pixels(self.box, width, height)
        if self.box is not None:
            shape = (cut_w * spec.ratio_h) / (cut_h * spec.ratio_w)  # 1.0 is exactly the ratio
            if abs(shape - 1) > TOLERANCE:
                raise ImageError(
                    _("The area you chose does not have the right shape. Choose it again.")
                )
        if cut_w * spec.ratio_h > cut_h * spec.ratio_w:  # too wide: trim both sides
            new_w = cut_h * spec.ratio_w // spec.ratio_h
            left, cut_w = left + (cut_w - new_w) // 2, new_w
        else:  # too tall: trim top and bottom
            new_h = cut_w * spec.ratio_h // spec.ratio_w
            top, cut_h = top + (cut_h - new_h) // 2, new_h
        if min(cut_w, cut_h) < MIN_SIDE:
            raise ImageError(
                _(
                    "This picture is too small. Choose one that is at least %(side)s pixels wide and high."
                )
                % {"side": MIN_SIDE}
            )
        piece = picture.crop((left, top, left + cut_w, top + cut_h))
        if cut_w > spec.max_width:
            piece = piece.resize(
                (spec.max_width, spec.max_width * spec.ratio_h // spec.ratio_w),
                Image.Resampling.LANCZOS,
            )
        return piece


def _pixels(box, width, height):
    """(left, top, width, height) in pixels: the drawn rectangle checked against the real picture, or the largest centred one."""
    if box is None:
        return 0, 0, width, height  # the caller trims it to the ratio, which centres it
    x, y, w, h = box
    left, top = round(x * width), round(y * height)
    cut_w, cut_h = round(w * width), round(h * height)
    cut_w, cut_h = min(cut_w, width - left), min(cut_h, height - top)
    if cut_w < 1 or cut_h < 1:
        raise ImageError(_("The area you chose could not be used. Choose it again."))
    return left, top, cut_w, cut_h


def from_post(post, spec):
    """The crop the form asked for. No rectangle at all (no JavaScript, or nothing chosen) means the centre; a rectangle that is half there, not a number, outside the picture or empty is refused with a plain message."""
    values = [post.get(name, "") for name in FIELDS]
    if not any(isinstance(value, str) and value.strip() for value in values):
        return Crop(spec)
    try:
        x, y, w, h = (_number(value) for value in values)
    except ValueError:
        raise ImageError(_("The area you chose could not be used. Choose it again.")) from None
    if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 + SLACK and 0 < h <= 1 + SLACK):
        raise ImageError(_("The area you chose could not be used. Choose it again."))
    if x + w > 1 + SLACK or y + h > 1 + SLACK:
        raise ImageError(_("The area you chose could not be used. Choose it again."))
    return Crop(spec, (x, y, min(w, 1 - x), min(h, 1 - y)))


def _number(text):
    """A finite number from a short text, or ValueError."""
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
        raise ValueError("not a number")
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("not finite")
    return value
