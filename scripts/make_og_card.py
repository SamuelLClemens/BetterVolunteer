"""Link-preview image maker (slice L4): the logo on a brand colour at 1200 by 630 px, the size that Facebook, LinkedIn, X and messaging apps show large. Run `uv run python scripts/make_og_card.py` after the logo changes (slice B1); `--background '#rrggbb'` and `--out FILE` try another colour without touching the site's file."""
# The image carries no words, so it is right on every language's page. It is made from the logo and a brand colour, never from the crowd
# hero, whose licence is open (docs/PLAN.md, legal item 9). The logo is a flat picture on white: its white surround is made transparent
# (the edge pixels keep the share of ink they had, so no white halo shows on the colour).

import argparse
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

IMG = Path(__file__).resolve().parent.parent / "apps" / "core" / "static" / "core" / "img"
SIZE = (1200, 630)
BACKGROUND = "#57aee8"  # the brand sky, --c-sky in static/css/tokens.css
LOGO_HEIGHT = 380  # of the 630 px; the interim logo is only 200 px, so a larger logo would be soft
WHITE = 240  # a pixel lighter than this in every channel, joined to the picture's edge, is surround


def cut_out(logo):
    """The logo with its white surround transparent."""
    rgb = logo.convert("RGB")
    light = ImageChops.darker(ImageChops.darker(*rgb.split()[:2]), rgb.split()[2]).point(
        lambda v: 255 if v >= WHITE else 0
    )
    for corner in (
        (0, 0),
        (rgb.width - 1, 0),
        (0, rgb.height - 1),
        (rgb.width - 1, rgb.height - 1),
    ):
        ImageDraw.floodfill(light, corner, 128)  # marks the surround that touches the edge
    outside = light.point(lambda v: 255 if v == 128 else 0)
    near = outside.filter(ImageFilter.MaxFilter(5))  # the surround and two pixels of edge
    pixels, out = rgb.load(), Image.new("RGBA", rgb.size)
    for y in range(rgb.height):
        for x in range(rgb.width):
            if outside.getpixel((x, y)):
                continue  # stays transparent
            r, g, b = pixels[x, y]
            alpha = 1.0
            if near.getpixel((x, y)):  # an edge pixel: ink mixed with white, so take the white away
                alpha = max(255 - r, 255 - g, 255 - b) / 255 or 1 / 255
                r, g, b = (
                    round(min(255, max(0, (c - 255 * (1 - alpha)) / alpha))) for c in (r, g, b)
                )
            out.putpixel((x, y), (r, g, b, round(alpha * 255)))
    return out.crop(out.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())


def card(logo, background):
    art = cut_out(logo)
    scale = LOGO_HEIGHT / art.height
    art = art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)
    canvas = Image.new("RGB", SIZE, background)
    canvas.paste(art, ((SIZE[0] - art.width) // 2, (SIZE[1] - art.height) // 2), art)
    return canvas


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--background", default=BACKGROUND)
    parser.add_argument("--out", default=str(IMG / "og-card.png"))
    args = parser.parse_args()
    image = card(Image.open(IMG / "logo-interim.png"), args.background)
    image.save(args.out, optimize=True)
    print(args.out, image.size, Path(args.out).stat().st_size, "bytes")


if __name__ == "__main__":
    main()
