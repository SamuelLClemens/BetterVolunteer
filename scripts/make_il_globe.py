"""Draw the Israel-facing Earth head (slice IL globe): the land of Europe, Africa and the Middle East on a globe turned toward Israel, for the guide's four poses and the header logo mark. Built OFF."""
# Usage: uv run python scripts/make_il_globe.py [--rebuild-coast ne_50m_land.geojson]
# Source of the land: Natural Earth 1:50m land (naturalearthdata.com), public domain: "no permission is needed to use, copy or sell" the data (naturalearthdata.com/about/terms-of-use).
# --rebuild-coast reads that file once and writes the small cut kept in scripts/il_globe_coast.json (about 60 KB: this region only, simplified). The drawing needs only the cut.
# No borders and no text are drawn: land and sea only. At head size Israel is the shore at the centre of the globe, where the Mediterranean, Sinai and the Red Sea meet.
# The globe is the shape of the B1 globe (same centre and radius, same ocean and land colours); make_mascot.py places it exactly as it places the Americas.

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_mascot  # noqa: E402  (the same folder: this script places the new globe with the old script's own drawing)

ROOT = Path(__file__).resolve().parent.parent
COAST = Path(__file__).resolve().parent / "il_globe_coast.json"
CENTRE = (
    29.0,
    33.0,
)  # latitude and longitude the globe is turned to: Israel sits just north of the middle
R = 24.45  # the B1 globe's radius, and its centre below, in the logo's own units
CX, CY = 121.45, 58.45
MIN_SPAN = 1.2  # degrees: smaller islands are left out
KEEP = 100  # degrees from the centre: the cut keeps only what a globe turned to Israel can show


def distance(lat, lon, centre=CENTRE):
    p1, p2 = math.radians(lat), math.radians(centre[0])
    dl = math.radians(lon - centre[1])
    c = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def simplify(points, tolerance):
    """Douglas-Peucker on a list of (x, y): the same outline with far fewer points."""
    if len(points) < 3:
        return points
    (x1, y1), (x2, y2) = points[0], points[-1]
    length = math.hypot(x2 - x1, y2 - y1) or 1e-12
    far, index = 0.0, 0
    for i in range(1, len(points) - 1):
        x, y = points[i]
        d = abs((y2 - y1) * x - (x2 - x1) * y + x2 * y1 - y2 * x1) / length
        if d > far:
            far, index = d, i
    if far <= tolerance:
        return [points[0], points[-1]]
    return simplify(points[: index + 1], tolerance)[:-1] + simplify(points[index:], tolerance)


def simplify_ring(ring, tolerance):
    """Simplify a closed shore: cut it at the point farthest from its start, so each half has two different ends."""
    if len(ring) < 4:
        return ring
    far = max(
        range(len(ring)), key=lambda i: math.hypot(ring[i][0] - ring[0][0], ring[i][1] - ring[0][1])
    )
    return (
        simplify(ring[: far + 1], tolerance)[:-1] + simplify(ring[far:] + [ring[0]], tolerance)[:-1]
    )


def rebuild_coast(source):
    """Cut the region out of the Natural Earth land file and write it small."""
    shapes = json.loads(Path(source).read_text(encoding="utf-8"))
    rings = []
    for feature in shapes["features"]:
        geometry = feature["geometry"]
        polygons = (
            geometry["coordinates"]
            if geometry["type"] == "MultiPolygon"
            else [geometry["coordinates"]]
        )
        for polygon in polygons:
            ring = polygon[0]  # the outer shore; lakes and holes are not drawn
            if not any(distance(lat, lon) < KEEP for lon, lat in ring):
                continue
            kept = [(lon, lat) for lon, lat in ring if distance(lat, lon) < KEEP]
            lons, lats = [pt[0] for pt in kept], [pt[1] for pt in kept]
            if max(max(lons) - min(lons), max(lats) - min(lats)) < MIN_SPAN:
                continue  # a speck at head size
            kept = simplify_ring(kept, 0.15)
            if len(kept) >= 3:
                rings.append([[round(lon, 2), round(lat, 2)] for lon, lat in kept])
    COAST.write_text(
        json.dumps(
            {"source": "Natural Earth 1:50m land, public domain", "rings": rings},
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    print(COAST, sum(len(r) for r in rings), "points in", len(rings), "rings")


def project(lat, lon):
    """Orthographic view of the sphere turned to CENTRE: (x, y) in -1..1 and whether the point faces us."""
    p, p0 = math.radians(lat), math.radians(CENTRE[0])
    dl = math.radians(lon - CENTRE[1])
    x = math.cos(p) * math.sin(dl)
    y = math.cos(p0) * math.sin(p) - math.sin(p0) * math.cos(p) * math.cos(dl)
    facing = math.sin(p0) * math.sin(p) + math.cos(p0) * math.cos(p) * math.cos(dl) >= 0
    return x, y, facing


def to_logo(x, y, frame=(CX, CY, R)):
    cx, cy, r = frame
    return cx + r * x, cy - r * y


def edge(a, b, step=1.0):
    """Points of the great-circle edge from a to b, a degree apart, so a long edge bends with the globe."""
    (lon1, lat1), (lon2, lat2) = a, b
    d = max(abs(lon2 - lon1), abs(lat2 - lat1))
    n = max(1, int(d / step))
    return [(lon1 + (lon2 - lon1) * i / n, lat1 + (lat2 - lat1) * i / n) for i in range(1, n + 1)]


def ring_path(ring, frame=(CX, CY, R), coarse=1.0):
    """One shore as an SVG path: points behind the globe are laid on its rim, so the land runs off the edge."""
    pts = []
    first = ring[0]
    walk = [first]
    for a, b in zip(ring, ring[1:] + [ring[0]], strict=True):
        walk += edge(a, b)
    for lon, lat in walk:
        x, y, facing = project(lat, lon)
        if not facing:
            norm = math.hypot(x, y) or 1.0
            x, y = x / norm, y / norm
        pts.append(to_logo(x, y, frame))
    if not any(project(lat, lon)[2] for lon, lat in walk):
        return ""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if max(max(xs) - min(xs), max(ys) - min(ys)) < coarse:
        return ""  # smaller than a pixel at head size
    pts = simplify_ring(pts, 0.1 * coarse)
    if len(pts) < 3:
        return ""
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z"


def land_path(frame=(CX, CY, R), coarse=1.0):
    rings = json.loads(COAST.read_text(encoding="utf-8"))["rings"]
    return " ".join(
        p for p in (ring_path([tuple(pt) for pt in ring], frame, coarse) for ring in rings) if p
    )


def ocean_path(frame=(CX, CY, R)):
    """The sea is the whole disc."""
    cx, cy, r = frame
    return f"M{cx - r:.2f},{cy:.2f} a{r},{r} 0 1,0 {2 * r:.2f},0 a{r},{r} 0 1,0 {-2 * r:.2f},0Z"


def mark_svg(source):
    """The header logo mark: the small-size B1 logo (no letters) with only its globe replaced by the Israel-facing one. Figure, cape and colours are the file's own."""
    frame = (125.0, 58.5, 24.5)  # the small logo's globe: centre and radius
    text = Path(source).read_text(encoding="utf-8")
    globe = (
        f'<circle cx="125.00" cy="58.50" r="24.50" fill="url(#g-ocean)"/>\n'
        f'<path fill="url(#g-land)" fill-rule="evenodd" d="{land_path(frame, 3.0)}"/>\n'
        '<circle cx="125.00" cy="58.50" r="24.50" fill="url(#g-limb)"/>\n'
        '<circle cx="125.00" cy="58.50" r="24.50" fill="url(#g-glint)"/>'
    )
    text, n = re.subn(
        r'(<g clip-path="url\(#globe-clip\)">\n).*?(\n</g>)',
        lambda m: m.group(1) + globe + m.group(2),
        text,
        flags=re.S,
    )
    if n != 1:
        raise SystemExit("the small logo has no globe group")
    text = re.sub(
        r"<!--.*?-->",
        "<!-- Land outlines: Natural Earth 1:50m, public domain, drawn by scripts/make_il_globe.py. Figure and cape: the small B1 logo. -->",
        text,
        count=1,
        flags=re.S,
    )
    return re.sub(
        r"<title>.*?</title>",
        "<title>Better Volunteer logo mark, globe turned to Israel</title>",
        text,
        count=1,
    )


def draw_all(out, mark_source):
    """The four poses facing right and left with the Israel-facing globe (`<pose>-il.svg`, `<pose>-il-rtl.svg`) and the header mark (`mark-il.svg`)."""
    shapes = make_mascot.Shapes(
        cape=make_mascot.source_shapes(make_mascot.ROOT / "static/brand/logo-b1-smooth.svg").cape,
        ocean=ocean_path(),
        land=land_path(),
    )
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for key in make_mascot.POSES:
        for mirror in (False, True):
            path = out / f"{key}-il-rtl.svg" if mirror else out / f"{key}-il.svg"
            path.write_text(make_mascot.build(key, mirror, shapes), encoding="utf-8")
            written.append(path)
    (out / "mark-il.svg").write_text(mark_svg(mark_source), encoding="utf-8")
    return written + [out / "mark-il.svg"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild-coast", metavar="NE_50M_LAND_GEOJSON")
    parser.add_argument("--out", default=str(ROOT / "static/brand/mascot"))
    parser.add_argument(
        "--mark-source", default=str(ROOT / "static/brand/logo-small-black-body-red-cape.svg")
    )
    args = parser.parse_args(argv)
    if args.rebuild_coast:
        rebuild_coast(args.rebuild_coast)
    for path in draw_all(Path(args.out), args.mark_source):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
