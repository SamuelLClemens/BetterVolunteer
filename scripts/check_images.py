"""Guard (BV-D4): every content image in a template carries width and height, so the browser reserves its space and the page does not shift when the file arrives (static template check)."""
# Usage: uv run python scripts/check_images.py   (also run by scripts/check.py)
# An img tag in a template needs both attributes, or an entry in ALLOWED with the reason its space is reserved another way.

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAG = re.compile(r"<img\b(?:[^>{]|\{[^}]*\})*>", re.S)
ALLOWED = {  # template path: reason its space is reserved without width and height attributes
    "apps/profiles/templates/profiles/picture.html": "the crop image is sized by the crop script inside a fixed frame",
    "apps/bizpage/templates/bizpage/_picture_form.html": "preview size is fixed in bizpage.css (8rem square, 3 to 1 banner)",
    "apps/memories/templates/memories/detail.html": "member uploads of unknown size, lazy, full-width rows",
    "apps/memories/templates/memories/shared.html": "member uploads of unknown size, lazy, full-width rows",
}


def check_images(files=None, read=None):
    errors = []
    for path in sorted((ROOT / "apps").rglob("*.html")) + sorted(
        (ROOT / "templates").rglob("*.html")
    ):
        rel = path.relative_to(ROOT).as_posix()
        if rel in ALLOWED:
            continue
        text = path.read_text(encoding="utf-8")
        for tag in TAG.findall(text):
            if not (re.search(r"\swidth=", tag) and re.search(r"\sheight=", tag)):
                errors.append(f"{rel}: img without width and height: {tag[:80]}")
    return errors


if __name__ == "__main__":
    problems = check_images()
    print("\n".join(problems) or "ok: every content image has width and height")
    sys.exit(1 if problems else 0)
