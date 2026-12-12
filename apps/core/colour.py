"""Colour maths for the design tokens: OKLCH and hex to sRGB, WCAG contrast, and the resolved colours of each theme in static/css/tokens.css."""

import math
import re
from functools import lru_cache
from pathlib import Path

TOKENS_CSS = Path(__file__).resolve().parents[2] / "static" / "css" / "tokens.css"
TEXT_RATIO, EDGE_RATIO = 4.5, 3.0  # WCAG 2.2 AA: text, and a graphic that carries meaning
READING_RATIO = 7.0  # WCAG AAA for text: the bar for every text colour of the theme (the owner asked for more than AA)

_OKLCH = re.compile(r"oklch\(\s*([\d.]+)\s+([\d.]+)\s+([\d.]+)(?:\s*/\s*[\d.%]+)?\s*\)")
_HEX = re.compile(r"#([0-9a-fA-F]{6})\b")


def oklch_to_linear(lightness, chroma, hue):
    """Linear sRGB (may fall outside 0 to 1) of an OKLCH colour."""
    a = chroma * math.cos(math.radians(hue))
    b = chroma * math.sin(math.radians(hue))
    l_ = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (
        4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
        -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
        -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_,
    )


def in_gamut(lightness, chroma, hue, slack=0.004):
    return all(-slack <= c <= 1 + slack for c in oklch_to_linear(lightness, chroma, hue))


def _encode(linear):
    clipped = min(1.0, max(0.0, linear))
    return 12.92 * clipped if clipped <= 0.0031308 else 1.055 * clipped ** (1 / 2.4) - 0.055


def oklch_to_hex(lightness, chroma, hue):
    channels = oklch_to_linear(lightness, chroma, hue)
    return "#" + "".join(f"{round(_encode(c) * 255):02x}" for c in channels)


def hex_to_oklch(colour):
    """(lightness, chroma, hue) of #rrggbb, rounded the way the tokens write them."""
    rgb = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    l_ = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m_ = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s_ = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    lab_l = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    lab_a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    lab_b = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    hue = math.degrees(math.atan2(lab_b, lab_a)) % 360
    return round(lab_l, 3), round(math.hypot(lab_a, lab_b), 3), round(hue, 1)


def luminance(colour):
    linear = []
    for i in (1, 3, 5):
        c = int(colour[i : i + 2], 16) / 255
        linear.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first, second):
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def _split_light_dark(value):
    """(light, dark) of 'light-dark(a, b)' split at the top-level comma, else None."""
    value = value.strip()
    if not (value.startswith("light-dark(") and value.endswith(")")):
        return None
    inner, depth = value[len("light-dark(") : -1], 0
    for index, char in enumerate(inner):
        depth += (char == "(") - (char == ")")
        if char == "," and depth == 0:
            return inner[:index].strip(), inner[index + 1 :].strip()
    return None


def _to_hex(value):
    """#rrggbb of a hex or oklch() value."""
    if match := _HEX.fullmatch(value.strip()):
        return "#" + match.group(1).lower()
    if match := _OKLCH.fullmatch(value.strip()):
        return oklch_to_hex(*(float(part) for part in match.groups()))
    raise ValueError(f"not a colour: {value!r}")


def _main_block(css):
    """The tokens of browsers that support oklch() and light-dark(): all before the sRGB fallback."""
    return css.split("@supports not", 1)[0]


@lru_cache(maxsize=4)
def theme_colours(theme, path=TOKENS_CSS):
    """Every colour token of 'light' or 'dark' as #rrggbb, with var() references resolved."""
    raw = dict(re.findall(r"(--[a-z0-9-]+):\s*([^;]+);", _main_block(Path(path).read_text())))

    def pick(value):
        pair = _split_light_dark(value)
        return (pair[0] if theme == "light" else pair[1]) if pair else value.strip()

    def resolve(name):
        value = pick(raw[name])
        for _ in range(8):
            ref = re.fullmatch(r"var\((--[a-z0-9-]+)\)", value)
            if not ref:
                break
            value = pick(raw[ref.group(1)])
        return value

    found = {}
    for name in raw:
        try:
            found[name] = _to_hex(resolve(name))
        except (ValueError, KeyError):
            continue
    return found


def fallback_colours(path=TOKENS_CSS):
    """The sRGB fallback block (the light theme, before its dark-mode block): token to #rrggbb."""
    block = Path(path).read_text().split("@supports not", 1)[1].split("@media", 1)[0]
    pattern = r"(--[a-z0-9-]+):\s*#([0-9a-fA-F]{6})\s*;"
    return {name: "#" + digits.lower() for name, digits in re.findall(pattern, block)}


def _rules(css):
    """{selector: {property: value}} for the top-level rules of a sheet (comments removed)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return {
        " ".join(selector.split()): dict(re.findall(r"([-a-z0-9]+):\s*([^;]+);", body))
        for selector, body in re.findall(r"(?m)^([.:\w\[\]=\",\-\s]+?)\s*\{([^{}]*)\}", css)
    }


def always_dark_rule(path=TOKENS_CSS):
    """(selectors, declarations) of the rule at the end of the tokens that makes regions dark in both themes."""
    for selector, declarations in _rules(
        Path(path).read_text().split("@supports not", 1)[1]
    ).items():
        if declarations.get("color-scheme") == "dark":
            return selector.replace(" ", "").split(","), declarations
    raise ValueError("no rule with color-scheme: dark in the tokens")


def legacy_colours(theme, region=False, path=TOKENS_CSS):
    """Every colour token as a browser WITHOUT light-dark() resolves it, as #rrggbb: the sRGB fallback block, its dark-mode block when `theme` is 'dark', and (with `region`) the always-dark rule on top."""
    css = Path(path).read_text()
    found = fallback_colours(path)
    layers = []
    if theme == "dark":
        media = css.split("@media (prefers-color-scheme: dark)", 1)[1].split("}", 1)[0]
        layers.append(dict(re.findall(r"(--[a-z0-9-]+):\s*([^;]+);", media)))
    if region:
        layers.append(always_dark_rule(path)[1])
    for layer in layers:
        for name, value in layer.items():
            if name.startswith("--"):
                ref = re.fullmatch(r"var\((--[a-z0-9-]+)\)", value.strip())
                try:
                    found[name] = found[ref.group(1)] if ref else _to_hex(value)
                except (KeyError, ValueError):
                    found.pop(
                        name, None
                    )  # not a plain colour (a color-mix() tint): nothing to measure
    return found


def gamut_errors(path=TOKENS_CSS):
    """oklch() values that fall outside sRGB (a browser would map them, so the measured hex would be off)."""
    return [
        match.group(0)
        for match in _OKLCH.finditer(_main_block(Path(path).read_text()))
        if not in_gamut(*(float(part) for part in match.groups()))
    ]


# The three track colour themes (TR1), in the order of the doors on the home page; the same names as `nav.TRACKS`.
TRACKS = ("volunteer", "nonprofit", "business")
SURFACES = ("--bg", "--surface", "--surface-2")
# Pairs the design must keep readable, in both themes: text on its background (7:1, AAA), graphics and
# field edges against the page (3:1). Teal is a fill, not a line, on the light page, so only its
# dark-theme edge is measured (its ink on it is measured as text).
TEXT_PAIRS = [
    ("--text", "--bg"),
    ("--text", "--surface"),
    ("--text", "--surface-2"),
    ("--text-muted", "--bg"),
    ("--text-muted", "--surface"),
    ("--text-muted", "--surface-2"),
    ("--accent-text", "--bg"),
    ("--accent-text", "--surface"),
    ("--accent-text", "--surface-2"),
    ("--link", "--bg"),
    ("--link", "--surface"),
    ("--link", "--surface-2"),
    ("--on-accent", "--accent"),
    ("--on-coral", "--c-coral"),
    # each track's ink on its fill, and its text and bar colour on every surface
    *[(f"--on-track-{t}", f"--track-{t}") for t in TRACKS],
    *[(f"--track-{t}-text", s) for t in TRACKS for s in SURFACES],
]
# The page head, the closing band and the hero are dark in both themes: the text colours of the dark theme sit on the ink.
BAND_PAIRS = [
    ("--text", "--c-ink"),
    ("--text-muted", "--c-ink"),
    ("--link", "--c-ink"),
    ("--accent-text", "--c-ink"),
    ("--text", "--duo-dark"),
    ("--text-muted", "--duo-dark"),
    # a track's fill and text colour on the ink: a band's heading and glow
    *[(f"--track-{t}{kind}", "--c-ink") for t in TRACKS for kind in ("", "-text")],
]
EDGE_PAIRS = [
    ("--focus", "--bg"),
    ("--focus", "--surface"),
    ("--border-strong", "--bg"),
    ("--border-strong", "--surface"),
    ("--track-nonprofit", "--bg"),
    ("--track-business", "--bg"),
    ("--track-volunteer", "--bg"),
]
EDGE_EXEMPT = {
    ("light", "--track-volunteer", "--bg"),
    ("light", "--track-business", "--bg"),
}  # fills with ink on them; the tracks' text colours are measured as text


def report(theme, path=TOKENS_CSS):
    """(first, second, ratio, floor) for every measured pair of a theme."""
    found = theme_colours(theme, path)
    rows = [(a, b, contrast(found[a], found[b]), READING_RATIO) for a, b in TEXT_PAIRS]
    dark = theme_colours("dark", path)
    rows += [
        (f"{a} (dark, in a band)", b, contrast(dark[a], found[b]), READING_RATIO)
        for a, b in BAND_PAIRS
    ]
    rows += [
        (a, b, contrast(found[a], found[b]), EDGE_RATIO)
        for a, b in EDGE_PAIRS
        if (theme, a, b) not in EDGE_EXEMPT
    ]
    return rows


def legacy_report(theme, path=TOKENS_CSS):
    """(first, second, ratio, floor) for every measured pair as a browser WITHOUT light-dark() draws it: the page in `theme`, and the always-dark regions (page head, band, hero) on their ink or deep blue."""
    page, region = legacy_colours(theme, False, path), legacy_colours(theme, True, path)
    rows = [
        (f"{a} (no light-dark)", b, contrast(page[a], page[b]), READING_RATIO)
        for a, b in TEXT_PAIRS
    ]
    rows += [
        (f"{a} (no light-dark, in a band)", b, contrast(region[a], region[b]), READING_RATIO)
        for a, b in BAND_PAIRS
    ]
    rows += [
        (f"{a} (no light-dark)", b, contrast(page[a], page[b]), EDGE_RATIO)
        for a, b in EDGE_PAIRS
        if (theme, a, b) not in EDGE_EXEMPT
    ]
    return rows
