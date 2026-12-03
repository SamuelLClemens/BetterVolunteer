"""No-em-dash guard used by check.py (owner rule of 2026-12-02): no tracked text file holds an em dash (U+2014), written raw or as an HTML or JSON escape. Vendored code is left alone; it is data, not our text."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DASH = chr(0x2014)  # built from its code, so this file never holds the character itself
ESCAPES = (
    "&" + "mdash;",
    "&#" + "8212;",
    "&#x" + "2014;",
)  # the same character in HTML, split so this file stays clean
JSON_ESCAPE = "\\" + "u2014"  # in data files only: paste.py's regex needs it to read pasted text
EXEMPT = ("/vendor/",)
SKIP_EXT = (
    ".mo",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".woff",
    ".woff2",
    ".pdf",
    ".zip",
)
PATTERN = re.compile("|".join(re.escape(x) for x in (DASH,) + ESCAPES), re.I)
JSON_PATTERN = re.compile("|".join(re.escape(x) for x in (DASH, JSON_ESCAPE) + ESCAPES), re.I)


def check_dashes(files, read):
    """One error per file that holds an em dash, with the first line number."""
    errors = []
    for rel in files:
        if rel.lower().endswith(SKIP_EXT) or any(part in "/" + rel for part in EXEMPT):
            continue
        try:
            text = read(rel)
        except OSError:
            continue
        match = (JSON_PATTERN if rel.endswith(".json") else PATTERN).search(text)
        if match:
            line = text.count("\n", 0, match.start()) + 1
            errors.append(
                "%s:%d: em dash; use a comma, a colon, a period or ' - ' (owner rule, 2026-12-02)"
                % (rel, line)
            )
    return errors
