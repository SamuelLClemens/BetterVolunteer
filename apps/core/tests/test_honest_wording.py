"""Honest wording (L3): no page tells a visitor that something is "coming soon", "in a later release" or "not built yet", or that the site is a "pilot". Reads every string marked for translation in the features' templates and Python code."""

import re
from pathlib import Path

APPS = Path(__file__).resolve().parents[2]
FORBIDDEN = re.compile(
    r"\bpilot\b|coming soon|later releases?|not built|not open yet|will appear here", re.I
)
TEMPLATE_TAG = re.compile(r"""{%\s*(?:translate|trans)\s+(["'])(.+?)\1[^%]*%}""")
TEMPLATE_BLOCK = re.compile(r"{%\s*blocktranslate\b[^%]*%}(.+?){%\s*endblocktranslate\s*%}", re.S)
PYTHON_CALL = re.compile(r"""\b(?:_|gettext|gettext_lazy)\(\s*(["'])(.+?)\1\s*\)""", re.S)


def marked_strings(path):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        found = [m.group(2) for m in TEMPLATE_TAG.finditer(text)]
        return found + [" ".join(m.group(1).split()) for m in TEMPLATE_BLOCK.finditer(text)]
    return [m.group(2) for m in PYTHON_CALL.finditer(text)]


def test_no_translated_string_promises_what_does_not_exist_or_calls_the_site_a_pilot():
    found = []
    for path in sorted(APPS.rglob("*")):
        parts = set(path.parts)
        if path.suffix not in (".html", ".py") or parts & {"tests", "migrations", "locale"}:
            continue
        found += [
            f"{path.relative_to(APPS.parent)}: {text}"
            for text in marked_strings(path)
            if FORBIDDEN.search(text)
        ]
    assert found == []
