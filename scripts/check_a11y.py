"""Guard (BV2-3): every img in a template has an alt attribute, and the shared field partial keeps its aria wiring between inputs, help and errors (static template check)."""
# Usage: uv run python scripts/check_a11y.py   (also run by scripts/check.py)
# Images: alt="" marks a decorative picture, any other alt describes it; no alt at all fails. Listed paths in ALLOWED need a reason.
# Field partial: a group's fieldset gets aria-describedby, and the help and error elements carry the ids Django's own aria-describedby on an input points at.

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAG = re.compile(r"<img\b(?:[^>{]|\{[^}]*\})*>", re.S)
ALLOWED = {}  # template path: reason an img there may have no alt attribute (none today)
PARTIAL = "apps/accounts/templates/accounts/_fields.html"
WIRING = (  # (what the partial must contain, why)
    ('id="{{ field.auto_id }}_helptext"', "help text id, named by the input's aria-describedby"),
    ('id="{{ field.auto_id }}_error"', "error list id, named by the input's aria-describedby"),
    ('role="alert"', "errors are announced"),
    ("aria-describedby=", "a fieldset group points at its help and errors"),
    ("field.aria_describedby", "the ids come from Django's own list, so they cannot drift"),
)


def template_files():
    return sorted(
        path
        for base in ("apps", "templates")
        if (ROOT / base).is_dir()
        for path in (ROOT / base).rglob("*.html")
    )


def check_a11y(files=None, read=None):
    errors = []
    for path in template_files():
        rel = path.relative_to(ROOT).as_posix()
        if rel in ALLOWED:
            continue
        for tag in TAG.findall(path.read_text(encoding="utf-8")):
            if not re.search(r"\salt=", tag):
                errors.append(f"{rel}: img without an alt attribute: {tag[:80]}")
    partial = ROOT / PARTIAL
    text = partial.read_text(encoding="utf-8") if partial.exists() else ""
    for needle, why in WIRING:
        if needle not in text:
            errors.append(f"{PARTIAL}: lost {needle} ({why})")
    return errors


if __name__ == "__main__":
    problems = check_a11y()
    print(
        "\n".join(problems) or "ok: every img has alt and the field partial keeps its aria wiring"
    )
    sys.exit(1 if problems else 0)
