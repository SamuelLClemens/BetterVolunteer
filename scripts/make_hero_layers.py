"""Splits the crowd hero photograph into four stacked layers (sky, mid crowd, dark crowd, black crowd) for the scroll depth effect; run: uv run python scripts/make_hero_layers.py (Pillow only, no AI tool)."""

from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "apps" / "pages" / "static" / "pages" / "img"
SOURCE = IMG / "hero-crowd.webp"
WIDTHS = (640, 960, 1440)

# The photograph holds three flat crowd greys (measured: brightness about 78, 30 and 0)
# over a blue sky. Each layer takes everything at or darker than its own grey, so a
# layer also covers the ground behind the layers in front of it and no hole opens when
# the layers move.
LAYERS = (
    ("crowd-mid", 104, 78),
    ("crowd-dark", 55, 30),
    ("crowd-black", 15, 0),
)
NEUTRAL_SPREAD = 12  # sky and cloud shadow carry blue; the crowd greys do not
CROWD_TOP = 430  # no crowd above this row (cloud shadows are grey too); the tallest hand starts near row 480
SMEAR_STEP = 6
SMEAR_PASSES = 60


def neutral_mask(img: Image.Image) -> Image.Image:
    r, g, b = img.split()
    top = ImageChops.lighter(ImageChops.lighter(r, g), b)
    low = ImageChops.darker(ImageChops.darker(r, g), b)
    spread = ImageChops.subtract(top, low)
    return spread.point(lambda s: 255 if s < NEUTRAL_SPREAD else 0)


def below(gray: Image.Image, limit: int) -> Image.Image:
    mask = gray.point(lambda v: 255 if v < limit else 0)
    mask.paste(0, (0, 0, mask.width, CROWD_TOP))
    return mask


def sky_plate(img: Image.Image, crowd: Image.Image) -> Image.Image:
    """The photograph with the crowd painted over by smearing the sky downwards."""
    hole = crowd.filter(ImageFilter.MaxFilter(9))
    valid = ImageChops.invert(hole)
    plate = img.copy()
    for _ in range(SMEAR_PASSES):
        moved = ImageChops.offset(plate, 0, SMEAR_STEP)
        moved_valid = ImageChops.offset(valid, 0, SMEAR_STEP)
        fresh = ImageChops.subtract(moved_valid, valid)
        plate.paste(moved, mask=fresh)
        valid = ImageChops.lighter(valid, moved_valid)
    return plate


def solid_layer(mask: Image.Image, grey: int) -> Image.Image:
    soft = mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.7))
    layer = Image.new("RGBA", mask.size, (grey, grey, grey, 0))
    layer.putalpha(soft)
    return layer


def save_sizes(layer: Image.Image, name: str, *, lossless: bool) -> None:
    for width in WIDTHS:
        height = round(layer.height * width / layer.width)
        small = layer.resize((width, height), Image.LANCZOS)
        target = IMG / f"hero-{name}-{width}.webp"
        if lossless:
            small.save(target, "WEBP", lossless=True, method=6)
        else:
            small.convert("RGB").save(target, "WEBP", quality=80, method=6)
        print(target.name, target.stat().st_size, "bytes")


def main() -> None:
    img = Image.open(SOURCE).convert("RGB")
    gray = img.convert("L")
    neutral = neutral_mask(img)
    masks = {name: ImageChops.multiply(neutral, below(gray, limit)) for name, limit, _ in LAYERS}
    save_sizes(sky_plate(img, masks["crowd-mid"]), "sky", lossless=False)
    for name, _, grey in LAYERS:
        save_sizes(solid_layer(masks[name], grey), name, lossless=True)


if __name__ == "__main__":
    main()
