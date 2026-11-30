"""Home-screen icon maker: cuts the 180, 192 and 512 px icons and the 512 px maskable icon (opaque white, no transparency) from the interim logo; run `uv run --with pillow python scripts/make_icons.py` (Pillow is not a project dependency)."""
# Rerun after the logo changes (slice B1). The logo is wider than tall, so it fills most of the width and leaves the corners empty for iOS's rounded mask.

from pathlib import Path

from PIL import Image, ImageChops

IMG = Path(__file__).resolve().parent.parent / "apps" / "core" / "static" / "core" / "img"
ICONS = {"apple-touch-icon.png": 180, "icon-192.png": 192, "icon-512.png": 512}
WIDTH = 0.84  # the logo's share of the icon width
MASKABLE_WIDTH = (
    0.56  # a mask may cut the outer 20 percent all round: the logo stays inside the safe circle
)
BACKGROUND = (255, 255, 255)


def trimmed(logo):
    """The logo without its white margin."""
    ink = ImageChops.difference(logo, Image.new("RGB", logo.size, BACKGROUND)).convert("L")
    return logo.crop(ink.point(lambda v: 255 if v > 12 else 0).getbbox())


def icon(art, size, width=WIDTH):
    scale = size * width / art.width
    art = art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)
    canvas = Image.new("RGB", (size, size), BACKGROUND)
    canvas.paste(art, ((size - art.width) // 2, (size - art.height) // 2))
    return canvas


def main():
    art = trimmed(Image.open(IMG / "logo-interim.png").convert("RGB"))
    for name, size in ICONS.items():
        icon(art, size).save(IMG / name, optimize=True)
        print(name, size)
    icon(art, 512, MASKABLE_WIDTH).save(IMG / "icon-maskable-512.png", optimize=True)
    print("icon-maskable-512.png", 512)


if __name__ == "__main__":
    main()
