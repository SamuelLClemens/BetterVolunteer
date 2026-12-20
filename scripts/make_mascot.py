"""Draw the guide character's four poses (TR2) from the B1 logo vector: wave, cheer, think and point, each facing right and again facing left for right-to-left pages."""
# Usage: uv run python scripts/make_mascot.py [--source static/brand/logo-b1-smooth.svg] [--out static/brand/mascot]
# The globe (the Americas) and the cape are the shapes of the B1 vector; the figure is redrawn upright with the BV monogram on the chest and a white edge so it reads on
# dark and light pages. In a left-facing file only the body, cape and extras are turned: the globe and the letters are placed again, never mirrored.
# An illustrator replaces the pictures by hand (apps/mascot/README.md); this script is how the first four were made and how to redraw them, for example with another globe.

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
NS = {"s": "http://www.w3.org/2000/svg"}
BLACK, RED, WHITE, BLUE = "#070A09", "#B00202", "#FEFFFE", "#3A95CF"
EDGE = 7  # white edge added around every part (both sides together)
GLOBE = (121.45, 58.45, 24.45)  # centre and radius of the B1 globe


class Shapes(NamedTuple):
    cape: str
    ocean: str
    land: str


def tidy(d):
    """Round every number of a copied path to one decimal: the same shape, a smaller file."""
    return re.sub(r"-?\d+\.\d+", lambda m: f"{float(m.group()):.1f}".rstrip("0").rstrip("."), d)


def source_shapes(source):
    paths = ET.parse(source).getroot().findall(".//s:path", NS)  # noqa: S314  (a file of this repository)
    cape, _body, _white, ocean, land = (tidy(p.get("d")) for p in paths)
    return Shapes(cape, ocean, land)


def num(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def pts(points):
    return "M" + " L".join(f"{num(x)},{num(y)}" for x, y in points)


def flip(content, mirror):
    return f'<g transform="matrix(-1 0 0 1 200 0)">{content}</g>' if mirror else content


def part_svg(part, outline):
    kind, geom, size = part
    colour = WHITE if outline else BLACK
    if kind == "line":
        width = size + EDGE if outline else size
        return (
            f'<path d="{pts(geom)}" fill="none" stroke="{colour}" stroke-width="{num(width)}" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
        )
    radius = size + EDGE / 2 if outline else size
    return f'<circle cx="{num(geom[0])}" cy="{num(geom[1])}" r="{num(radius)}" fill="{colour}"/>'


def layer(parts):
    """One group of black parts: the white edge of the whole group first, then the black on top, so the group reads as one shape."""
    return "".join(part_svg(p, True) for p in parts) + "".join(part_svg(p, False) for p in parts)


def cape(shapes, ax, ay, angle, scale):
    move = f"translate({num(ax)} {num(ay)}) rotate({num(angle)}) scale({scale}) translate(-92 -74)"
    edge = num(EDGE / scale)
    return (
        f'<path transform="{move}" d="{shapes.cape}" fill="{WHITE}" stroke="{WHITE}" stroke-width="{edge}" '
        'stroke-linejoin="round" fill-rule="evenodd"/>'
        f'<path transform="{move}" d="{shapes.cape}" fill="{RED}" fill-rule="evenodd"/>'
    )


def head(shapes, cx, cy, r=27):
    s = r / GLOBE[2]
    move = f"translate({num(cx)} {num(cy)}) scale({s:.3f}) translate({-GLOBE[0]} {-GLOBE[1]})"
    return (
        f'<circle cx="{num(cx)}" cy="{num(cy)}" r="{num(r + EDGE / 2)}" fill="{WHITE}"/>'
        f'<g transform="{move}"><path fill="url(#globe-ocean)" fill-rule="evenodd" d="{shapes.ocean}"/>'
        f'<path fill="url(#globe-land)" fill-rule="evenodd" d="{shapes.land}"/></g>'
    )


def monogram(cx, cy):
    """B and V in white on the chest, drawn as strokes so no font is needed."""
    b = (
        f"M{num(cx - 14)},{num(cy - 9)} V{num(cy + 9)} M{num(cx - 14)},{num(cy - 9)} H{num(cx - 8)} "
        f"C{num(cx - 2)},{num(cy - 9)} {num(cx - 2)},{num(cy)} {num(cx - 8)},{num(cy)} H{num(cx - 14)} "
        f"M{num(cx - 8)},{num(cy)} C{num(cx)},{num(cy)} {num(cx)},{num(cy + 9)} {num(cx - 8)},{num(cy + 9)} H{num(cx - 14)}"
    )
    v = f"M{num(cx - 1)},{num(cy - 9)} L{num(cx + 5.5)},{num(cy + 9)} L{num(cx + 12)},{num(cy - 9)}"
    return (
        f'<path d="{b}" fill="none" stroke="{WHITE}" stroke-width="3.2" stroke-linejoin="round"/>'
        f'<path d="{v}" fill="none" stroke="{WHITE}" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def dot(x, y, r, colour):
    return f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}" fill="{colour}"/>'


def arc(d, colour, width=3):
    return f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{width}" stroke-linecap="round"/>'


def question_mark(cx, cy):
    d = (
        f"M{num(cx - 7)},{num(cy - 7)} C{num(cx - 7)},{num(cy - 20)} {num(cx + 9)},{num(cy - 20)} {num(cx + 9)},{num(cy - 8)} "
        f"C{num(cx + 9)},{num(cy)} {num(cx)},{num(cy)} {num(cx)},{num(cy + 9)}"
    )
    return (
        f'<path d="{d}" fill="none" stroke="{WHITE}" stroke-width="10" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{num(cx)}" cy="{num(cy + 18)}" r="6.5" fill="{WHITE}"/>'
        f'<path d="{d}" fill="none" stroke="{RED}" stroke-width="4.4" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{num(cx)}" cy="{num(cy + 18)}" r="3.2" fill="{RED}"/>'
    )


# A part is ("line", [points], width) or ("dot", (x, y), radius); a pose lists them back to front: `back` (behind the body), `core` (torso and legs), `front` (in front of it).
TORSO = [
    ("line", [(100, 97), (100, 104)], 44),
    ("line", [(100, 108), (100, 114)], 40),
    ("line", [(100, 118), (100, 121)], 35),
]
LEGS = [
    ("line", [(92, 128), (89, 166), (100, 170)], 17),
    ("line", [(108, 128), (114, 164), (125, 168)], 17),
]
RELAXED_ARM = ("line", [(84, 98), (70, 118), (74, 136)], 15)

POSES = {
    "wave": dict(
        title="Better Volunteer waves hello",
        head=(108, 50),
        chest=(100, 112),
        cape=(90, 92, -6, 1.0),
        back=[RELAXED_ARM],
        core=[*TORSO, *LEGS],
        front=[("line", [(116, 98), (139, 92), (147, 66)], 15), ("dot", (147.5, 56), 9.5)],
        extras=[arc("M163,44 Q171,54 163,64", BLUE), arc("M172,40 Q182,54 172,68", BLUE)],
        marks=[],
    ),
    "cheer": dict(
        title="Better Volunteer cheers with both arms up",
        head=(104, 54),
        chest=(100, 114),
        cape=(92, 96, -4, 0.95),
        back=[("line", [(84, 100), (64, 82), (58, 54)], 15), ("dot", (57.5, 45), 9.5)],
        core=[
            *TORSO,
            ("line", [(92, 128), (76, 146), (80, 164), (91, 167)], 17),
            ("line", [(108, 128), (124, 146), (118, 162), (129, 165)], 17),
        ],
        front=[("line", [(116, 100), (136, 82), (142, 54)], 15), ("dot", (142.5, 45), 9.5)],
        extras=[
            dot(40, 36, 4, RED),
            dot(160, 30, 4, BLUE),
            dot(176, 66, 3.2, RED),
            dot(30, 78, 3.2, BLUE),
            dot(108, 14, 3.2, RED),
            dot(74, 20, 3.2, BLUE),
        ],
        marks=[],
    ),
    "think": dict(
        title="Better Volunteer thinks with a hand on the chin",
        head=(104, 52),
        chest=(100, 114),
        cape=(90, 92, -10, 0.95),
        back=[("line", [(84, 98), (72, 118), (76, 134)], 15)],
        core=[*TORSO, *LEGS],
        front=[("line", [(116, 98), (130, 117), (110, 92)], 15), ("dot", (107, 88), 9)],
        extras=[],
        marks=[(150, 30)],  # a question mark: placed again in a left-facing file, never mirrored
    ),
    "point": dict(
        title="Better Volunteer points the way",
        head=(110, 52),
        chest=(100, 112),
        cape=(90, 92, -2, 1.0),
        back=[("line", [(84, 98), (72, 118), (76, 134)], 15)],
        core=[*TORSO, *LEGS],
        front=[
            ("line", [(116, 98), (146, 94)], 15),
            ("dot", (150, 93), 9),
            ("line", [(154, 90), (174, 87)], 6.5),
        ],
        extras=[],
        marks=[],
    ),
}

DEFS = (
    '<defs><radialGradient id="globe-ocean" gradientUnits="userSpaceOnUse" cx="121" cy="58" r="27" fx="113" fy="50">'
    '<stop offset="0" stop-color="#74C7D4"/><stop offset="0.45" stop-color="#3A95CF"/><stop offset="1" stop-color="#1E6FB5"/>'
    '</radialGradient><radialGradient id="globe-land" gradientUnits="userSpaceOnUse" cx="121" cy="58" r="27" fx="113" fy="50">'
    '<stop offset="0" stop-color="#1E7A0E"/><stop offset="0.5" stop-color="#17600B"/><stop offset="1" stop-color="#10330F"/>'
    "</radialGradient></defs>"
)


def build(key, mirror, shapes):
    """One pose as an SVG document, facing right or (mirror) left."""
    p = POSES[key]
    hx, hy = p["head"]
    mx, my = p["chest"]
    pos = (
        (lambda x: 200 - x) if mirror else (lambda x: x)
    )  # items that must not flip are placed at the mirrored spot
    parts = [
        f'<g id="cape">{flip(cape(shapes, *p["cape"]), mirror)}</g>',
        f'<g id="body">{flip(layer(p["back"]) + layer(p["core"]), mirror)}</g>',
        f'<g id="monogram">{monogram(pos(mx), my)}</g>',
        f'<g id="front">{flip(layer(p["front"]), mirror)}</g>',
        f'<g id="head">{head(shapes, pos(hx), hy)}</g>',
    ]
    extras = "".join(p["extras"])
    if extras:
        parts.append(f'<g id="extras">{flip(extras, mirror)}</g>')
    parts += [f'<g id="mark">{question_mark(pos(x), y)}</g>' for x, y in p["marks"]]
    title = p["title"] + (" (drawn for right-to-left pages)" if mirror else "")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="200" height="200" role="img">\n'
        f"<title>{title}</title>\n{DEFS}\n" + "\n".join(parts) + "\n</svg>\n"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(ROOT / "static/brand/logo-b1-smooth.svg"))
    parser.add_argument("--out", default=str(ROOT / "static/brand/mascot"))
    args = parser.parse_args(argv)
    shapes = source_shapes(args.source)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for key in POSES:
        for mirror in (False, True):
            name = f"{key}-rtl.svg" if mirror else f"{key}.svg"
            (out / name).write_text(build(key, mirror, shapes), encoding="utf-8")
            print(out / name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
