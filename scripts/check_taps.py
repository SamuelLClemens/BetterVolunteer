"""Guard (BV-D1): the phone shell keeps one header line, clears the fixed bottom bar, 44 px tick-box hit areas and 16 px text fields (static CSS check)."""
# Usage: uv run python scripts/check_taps.py   (also run by scripts/check.py)
# Measured in headless Chrome when the slice shipped: header 60 px (one line) at 375 px, tick boxes inside 44 px labels, fields at 16 px.
# A field under 16 px makes iOS zoom the page when it is focused; a tick box smaller than 44 px is hard to hit with a thumb.

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULE = re.compile(r"([^{}/][^{}]*)\{([^{}]*)\}")
FONT = re.compile(r"font-size\s*:\s*([^;]+);")
FIELD = re.compile(r"\b(?:input|select|textarea)\b")
NOT_TEXT = re.compile(r"checkbox|radio|range|color|hidden|submit|button")


def css_files():
    for base in ("static/css", "apps"):
        yield from sorted((ROOT / base).rglob("*.css"))


def too_small(value):
    """True when a font-size value is known to be under 16 px (a token under --fs-1, or a px/rem number under 16 px)."""
    value = value.strip()
    if re.fullmatch(r"var\(--fs-(?:00|0)\b[^)]*\)", value):
        return True
    m = re.fullmatch(r"([\d.]+)(px|rem|em)", value)
    return bool(m) and float(m.group(1)) * (16 if m.group(2) != "px" else 1) < 16


def check_taps(files=None, read=None):
    errors = []
    base = (ROOT / "static/css/base.css").read_text()
    shell = (ROOT / "apps/core/static/core/shell.css").read_text()
    if not re.search(r"font-size:\s*max\(var\(--fs-1\),\s*16px\)", base):
        errors.append("base.css: text fields must have font-size: max(var(--fs-1), 16px)")
    if not re.search(
        r"label:has\(> input\[type=\"checkbox\"\][^{]*\{[^}]*min-block-size:\s*44px", base
    ):
        errors.append("base.css: a label holding a checkbox or radio needs min-block-size: 44px")
    if not re.search(r"\.has-bar\s*\{[^}]*padding-block-end:\s*calc\(var\(--bottombar-h\)", base):
        errors.append("base.css: .has-bar must pad the page by the bottom bar height")
    topbar = re.search(r"\.topbar\s*\{([^}]*)\}", shell)
    if (
        not topbar
        or "block-size: var(--topbar-h)" not in topbar.group(1)
        or "flex-wrap" in topbar.group(1)
    ):
        errors.append("shell.css: .topbar must keep block-size: var(--topbar-h) and never wrap")
    if not re.search(r"\.brand-name\s*\{[^}]*white-space:\s*nowrap", shell):
        errors.append(
            "shell.css: .brand-name must be white-space: nowrap so the header stays one line"
        )
    for path in css_files():
        text = re.sub(r"/\*.*?\*/", "", path.read_text(), flags=re.S)
        for selector, body in RULE.findall(text):
            selector = selector.strip()
            if not FIELD.search(selector) or (NOT_TEXT.search(selector) and "not(" not in selector):
                continue
            for value in FONT.findall(body):
                if too_small(value):
                    errors.append(
                        f"{path.relative_to(ROOT)}: {selector.splitlines()[-1].strip()} sets font-size {value.strip()} (under 16 px)"
                    )
    return errors


if __name__ == "__main__":
    found = check_taps()
    print("\n".join(found) or "taps: shell, tick-box hit areas and field sizes hold")
    sys.exit(1 if found else 0)
