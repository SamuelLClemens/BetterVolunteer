#!/usr/bin/env python3
"""Project guards: run every check, report every failure, exit non-zero if any check failed."""
# Usage: uv run python scripts/check.py [--release] [--fast]   (--release also fails on untranslated strings; --fast skips SLOW checks)

import importlib.util
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_LINES = 300
LIMITS = {"CLAUDE.md": 100, "docs/HANDOFF.md": 40}
CHAR_LIMITS = {"docs/HANDOFF.md": 15_000}  # the line limit alone let 38,220 characters pass (H0)
README_MAX = 30
FONT_BUDGET = 120_000  # bytes of font files per script
SOURCE_EXT = (".py", ".html", ".js", ".css")
EXEMPT = ("/migrations/", "static/vendor/", "/vendor/", "static/css/bundle.css")
BLOCKED_EXT = tuple(".xlsx .xls .csv .pptx .docx .pdf .sqlite3 .pem .key .p12".split())
SLOW = {
    "sideways-375"
}  # headless Chrome, about 100 s; --fast skips it, CI and the full tier run it
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
STARTS = {".py": ('"""', "#"), ".html": ("{#",), ".js": ("//", "/*"), ".css": ("/*",)}
PHYSICAL = re.compile(
    r"(?<![\w-])(?:(?:margin|padding)-(?:left|right)|border-(?:left|right)(?:-[a-z]+)?"
    r"|border-(?:top|bottom)-(?:left|right)-radius|left|right)\s*:"
    r"|(?:text-align|float|clear)\s*:\s*(?:left|right)\b"
)
SECRET_PATTERNS = (
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Stripe live key", re.compile(r"\b(?:sk|rk)_live_[0-9A-Za-z]{20,}")),
    ("Slack token", re.compile(r"\bxox[abposr]-[0-9A-Za-z-]{10,}")),
    ("Resend API key", re.compile(r"\bre_[0-9A-Za-z]{8,}_[0-9A-Za-z]{16,}")),
    (
        "database URL with a password",
        re.compile(r"\b(?:postgres(?:ql)?|mysql)://[^\s:/@]+:[^\s@/]+@(?!localhost|127\.0\.0\.1)"),
    ),
)
ASSIGNMENT = re.compile(
    r"(?i)\b(?:secret|token|password|passwd|api_?key|private_?key)\w*[\"']?\s*[:=]\s*[\"']([^\"'\s]{20,})[\"']"
)
PLACEHOLDER = ("example", "changeme", "dev-only", "dummy", "placeholder", "not-a-secret", "${", "<")


def load_script(name):
    """Load a sibling script (map.py, check_i18n.py) as a module."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8", errors="replace")


def exempt(rel):
    return any(part in "/" + rel for part in EXEMPT)


def check_size(files):
    errors = []
    for rel in files:
        if rel in CHAR_LIMITS:
            chars, cap = len(read(rel)), CHAR_LIMITS[rel]
            if chars > cap:
                errors.append(
                    "%s: %d characters > %d; history goes to docs/HISTORY.md" % (rel, chars, cap)
                )
        if rel in LIMITS:
            limit = LIMITS[rel]
        elif rel.startswith("apps/") and rel.endswith("/README.md"):
            limit = README_MAX
        elif rel.startswith("apps/") and rel.endswith("/NOTES.md"):
            limit = MAX_LINES
        elif rel.endswith(SOURCE_EXT) and not exempt(rel):
            limit = MAX_LINES
        else:
            continue
        lines = len(read(rel).splitlines())
        if lines > limit:
            errors.append("%s: %d lines > %d; split it before adding more" % (rel, lines, limit))
    return errors


def check_js(files):
    """Parse every JS file as an ES module: node in CI, jsc on macOS."""
    errors = []
    node = shutil.which("node")
    for rel in files:
        if not rel.endswith(".js") or exempt(rel):
            continue
        if node:
            with tempfile.TemporaryDirectory() as tmp:
                copy = os.path.join(tmp, "check.mjs")
                shutil.copyfile(ROOT / rel, copy)
                result = subprocess.run([node, "--check", copy], capture_output=True, text=True)
            if result.returncode:
                errors.append("%s: %s" % (rel, (result.stderr.strip().splitlines() or [""])[-1]))
        elif os.path.exists(JSC):
            try:
                result = subprocess.run(
                    [JSC, "-m", str(ROOT / rel)], capture_output=True, text=True, timeout=8
                )
            except subprocess.TimeoutExpired:
                continue
            bad = [
                line
                for line in (result.stdout + result.stderr).splitlines()
                if "SyntaxError" in line
            ]
            if bad:
                errors.append("%s: %s" % (rel, bad[0]))
        else:
            return ["no JavaScript parser available (install node or run on macOS)"]
    return errors


def check_python(files):
    errors = []
    for rel in files:
        if rel.endswith(".py"):
            try:
                compile(read(rel), rel, "exec")
            except SyntaxError as exc:
                errors.append("%s:%s: %s" % (rel, exc.lineno, exc.msg))
    return errors


def check_purpose(files):
    errors = []
    for rel in files:
        ext = os.path.splitext(rel)[1]
        if ext not in STARTS or exempt(rel):
            continue
        text = read(rel)
        if rel.endswith("__init__.py") and not text.strip():
            continue
        lines = text.splitlines()
        if lines and lines[0].startswith("#!"):
            lines = lines[1:]
        first = lines[0].strip() if lines else ""
        if not first.startswith(STARTS[ext]) or len(re.sub(r"[#{}/*\"']", " ", first).split()) < 3:
            errors.append("%s: line 1 must state the file's purpose (it feeds docs/MAP.md)" % rel)
    return errors


def check_css(files):
    errors = []
    for rel in files:
        if not rel.endswith(".css") or exempt(rel):
            continue
        for number, line in enumerate(read(rel).splitlines(), 1):
            if "rtl-ok" not in line and PHYSICAL.search(line):
                errors.append(
                    "%s:%d: use logical properties (inline-start/end) so right-to-left pages work"
                    % (rel, number)
                )
    return errors


def entropy(value):
    return -sum(
        value.count(ch) / len(value) * math.log2(value.count(ch) / len(value)) for ch in set(value)
    )


def check_secrets(files):
    errors = []
    for rel in files:
        try:
            text = (ROOT / rel).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for name, pattern in SECRET_PATTERNS:
            if pattern.search(text):
                errors.append(
                    "%s: looks like a %s; remove it and rotate the credential" % (rel, name)
                )
        for match in ASSIGNMENT.finditer(text):
            value = match.group(1)
            if entropy(value) > 3.5 and not any(p in value.lower() for p in PLACEHOLDER):
                errors.append("%s: high-entropy value assigned to a secret-like name" % rel)
    return errors


def check_blocked(files):
    errors = []
    for rel in files:
        name = os.path.basename(rel)
        if (
            rel.lower().endswith(BLOCKED_EXT)
            or name == ".env"
            or (name.startswith(".env.") and name != ".env.example")
        ):
            errors.append(
                "%s: office, data, key and env files may hold personal data or secrets; keep them out of the project folder"
                % rel
            )
    return errors


def check_fonts(files):
    """Each script's self-hosted font files stay under 120 KB together (slice B2 budget)."""
    sizes = {}
    for rel in files:
        if rel.startswith("static/fonts/") and rel.endswith(".woff2"):
            script = re.sub(r"(-\d{3})?\.woff2$", "", os.path.basename(rel))
            sizes[script] = sizes.get(script, 0) + (ROOT / rel).stat().st_size
    return [
        "static/fonts: %s is %d bytes; keep each script under %d" % (script, size, FONT_BUDGET)
        for script, size in sorted(sizes.items())
        if size > FONT_BUDGET
    ]


def check_readmes(files):
    present = set(files)
    features = sorted(
        {rel.split("/")[1] for rel in files if rel.startswith("apps/") and rel.count("/") >= 2}
    )
    return [
        "apps/%s/README.md is missing (purpose, entry points, change recipes)" % f
        for f in features
        if "apps/%s/README.md" % f not in present
    ]


def check_map(files, project_map):
    """docs/MAP.md is built on each machine and never committed: guard the generator, not a copy."""
    errors = []
    if "docs/MAP.md" in files:
        errors.append(
            "docs/MAP.md is committed; it is generated and gitignored: git rm --cached docs/MAP.md"
        )
    try:
        project_map.render(files)
    except Exception as exc:
        errors.append("scripts/map.py cannot render the map: %s" % exc)
    return errors


def report(name, errors, note=""):
    print(
        "%-14s%s%s"
        % (name, "FAIL (%d)" % len(errors) if errors else "ok", "  " + note if note else "")
    )
    for error in errors[:25]:
        print("  - " + error)
    return 1 if errors else 0


def main():
    project_map = load_script("map")
    files = project_map.project_files()
    checks = (
        ("size", check_size),
        ("parse-js", check_js),
        ("parse-py", check_python),
        ("purpose", check_purpose),
        ("rtl-css", check_css),
        ("secrets", check_secrets),
        ("blocked-files", check_blocked),
        ("fonts", check_fonts),
        ("readmes", check_readmes),
        ("migrations", lambda fs: load_script("check_migrations").check_migrations(fs, read)),
        ("css-bundle", lambda fs: load_script("check_css_bundle").check_css_bundle(fs, read)),
        ("map", lambda fs: check_map(fs, project_map)),
        ("release", lambda fs: load_script("check_release").check_release(fs, read)),
        ("no-em-dash", lambda fs: load_script("check_dashes").check_dashes(fs, read)),
        ("integrations", lambda fs: load_script("check_integrations").check_integrations(fs, read)),
        ("data-sources", lambda fs: load_script("check_data_sources").check_data_sources(fs, read)),
        ("excepts", lambda fs: load_script("check_excepts").check_excepts(fs, read)),
        ("taps", lambda fs: load_script("check_taps").check_taps(fs, read)),
        ("images", lambda fs: load_script("check_images").check_images(fs, read)),
        ("sideways-375", lambda fs: load_script("check_sideways").check_sideways(fs, read)),
        ("a11y", lambda fs: load_script("check_a11y").check_a11y(fs, read)),
    )
    skip = SLOW if "--fast" in sys.argv else ()
    failed = sum(report(n, check(files)) for n, check in checks if n not in skip)
    errors, note = load_script("check_i18n").check_i18n(files, read, "--release" in sys.argv)
    failed += report("i18n", errors, note)
    print("all checks passed" if not failed else "%d check(s) failed" % failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
