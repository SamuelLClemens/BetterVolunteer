"""The link-preview picture of a public profile (slice C10b), drawn on request and never stored: the logo, then only the level, the bar and the verified hours a visitor may see, always in English because the font has no shaping for Hebrew or Arabic. It has no name and no photo, so it holds nothing a visitor could not read elsewhere. With neither level nor hours it is the site's own picture (core/img/og-card.png)."""

import io
import re
from functools import cache
from pathlib import Path

from django.utils import translation
from PIL import Image, ImageChops, ImageDraw, ImageFont

from apps.levels import ladder

from . import thermometer

ROOT = Path(__file__).resolve().parent.parent.parent
FONT = ROOT / "static" / "fonts" / "inter-latin.woff2"
SITE_CARD = ROOT / "apps" / "core" / "static" / "core" / "img" / "og-card.png"
LEVELS_CSS = ROOT / "apps" / "levels" / "static" / "levels" / "levels.css"
SIZE = (1200, 630)  # the size Facebook, LinkedIn, X and chat apps show large
SKY, DEEP, INK, MUTED, TRACK, WHITE = (
    "#57aee8",
    "#004e8f",
    "#030915",
    "#4b5563",
    "#dbe4ee",
    "#ffffff",
)  # tokens.css --c-sky, --c-sky-deep, --c-ink; the grey has 7.5:1 on white
PANEL = (470, 70, 1150, 560)
PAD = 48
LOGO_WIDTH = 400
BAR_HEIGHT = 30


def _font(weight, size):
    """Inter at this weight; Pillow's own font where the file will not load, so a card is never an error."""
    try:
        font = ImageFont.truetype(str(FONT), size)
        font.set_variation_by_axes([weight])
    except (OSError, ValueError):
        font = ImageFont.load_default(size)
    return font


@cache
def _logo():
    """The superhero mark cut out of the site's picture (its background is one flat colour) and sized for the left side."""
    base = Image.open(SITE_CARD).convert("RGB")
    flat = Image.new("RGB", base.size, base.getpixel((0, 0)))
    mark = base.crop(ImageChops.difference(base, flat).getbbox() or (0, 0, *base.size))
    return mark.resize((LOGO_WIDTH, round(mark.height * LOGO_WIDTH / mark.width)), Image.LANCZOS)


@cache
def _level_colours():
    """{level number: '#rrggbb'} from the first definition of each --level-N in levels.css (the one place the colours live)."""
    try:
        text = LEVELS_CSS.read_text(encoding="utf-8")
    except OSError:
        return {}
    colours = {}
    for number, code in re.findall(r"--level-(\d+):\s*(#[0-9a-fA-F]{6})", text):
        colours.setdefault(int(number), code)
    return colours


def site_picture():
    """The generic preview: the site's own picture, no member's data."""
    return SITE_CARD.read_bytes()


def _line(draw, y, text, weight, size, colour, width=PANEL[2] - PANEL[0] - 2 * PAD):
    """Draw one line from the panel's left edge, shrinking it until it fits; return the next free y."""
    while size > 28 and draw.textlength(text, font=_font(weight, size)) > width:
        size -= 4
    draw.text((PANEL[0] + PAD, y), text, font=_font(weight, size), fill=colour)
    return y + round(size * 1.35)


def _bar(draw, y, percent, colour):
    left, right = PANEL[0] + PAD, PANEL[2] - PAD
    draw.rounded_rectangle((left, y, right, y + BAR_HEIGHT), BAR_HEIGHT // 2, fill=TRACK)
    if percent > 0:
        reach = max(left + BAR_HEIGHT, left + round((right - left) * percent / 100))
        draw.rounded_rectangle((left, y, reach, y + BAR_HEIGHT), BAR_HEIGHT // 2, fill=colour)
    return y + BAR_HEIGHT + 18


def render(standing=None, hours=None):
    """PNG bytes of the card for a level (a levels Standing, or None when a visitor may not see it) and verified hours (a whole number, or None). Deterministic: the same figures give the same bytes."""
    if standing is None and hours is None:
        return site_picture()
    with translation.override("en"):
        card = Image.new("RGB", SIZE, SKY)
        card.paste(_logo(), (40, (SIZE[1] - _logo().height) // 2))
        draw = ImageDraw.Draw(card)
        draw.rounded_rectangle(PANEL, 36, fill=WHITE)
        y = _line(draw, PANEL[1] + 40, "Better Volunteer", 700, 34, DEEP)
        if standing is not None:
            level = standing.level
            if level.number:
                y = _line(draw, y + 6, f"{level.fruit_name} level", 700, 78, INK)
                total = len(ladder.all_levels())
                y = _line(draw, y, f"Level {level.number} of {total}", 500, 36, MUTED)
            t = thermometer.build(standing)
            y = _bar(draw, y + 22, t.percent, _level_colours().get(t.colour_level, DEEP))
            caption = "Top level reached" if t.at_top else f"{t.hours_to_next} h to {t.next_fruit}"
            y = _line(draw, y, caption, 500, 30, INK)
        if hours is not None:
            unit = "hour" if hours == 1 else "hours"
            if standing is not None:
                _line(draw, y + 30, f"{hours:,} verified volunteer {unit}", 700, 46, DEEP)
            else:  # the hours alone: the figure large, its words beneath
                y = _line(draw, y + 50, f"{hours:,}", 800, 150, INK)
                _line(draw, y - 10, f"verified volunteer {unit}", 600, 46, DEEP)
        out = io.BytesIO()
        card.save(out, "PNG", optimize=True)
    return out.getvalue()
