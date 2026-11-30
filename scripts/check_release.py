"""Release guard used by check.py (slice F1): the version is derived from the shipped files, so this proves it cannot miss one. Every tracked file that ships is in the hash, a changed, added or removed file changes the version, and no version is written by hand anywhere."""

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HAND_WRITTEN = re.compile(r"bv-release-[0-9a-f]{6,}|\bRELEASE\s*=\s*[\"'][0-9a-f]{6,}[\"']")
BANNED_NAMES = {"version.json", "release.json", "release-manifest.json", "asset-manifest.json"}


def load_release():
    spec = importlib.util.spec_from_file_location("bv_release", ROOT / "apps/core/release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ships(rel):
    """True for a tracked path the service worker's release must cover."""
    if rel == "apps/core/sw.js" or rel.startswith("static/"):
        return True
    parts = rel.split("/")
    if parts[0] != "apps" or len(parts) < 4:
        return False
    if "static" in parts[2:-1] or "templates" in parts[2:-1]:
        return True
    return parts[2] == "locale" and rel.endswith(".po")


def check_release(files, read):
    errors = []
    release = load_release()
    shipped = release.shipped_files(ROOT)
    for rel in files:
        if ships(rel) and (ROOT / rel).is_file() and rel not in shipped:
            if Path(rel).name not in release.SKIP_NAMES:
                errors.append(
                    "%s ships but is not in the release hash (apps/core/release.py)" % rel
                )
        if Path(rel).name in BANNED_NAMES and "/" in rel and not rel.startswith("docs/"):
            errors.append(
                "%s: a committed version or manifest file is never kept; it is derived" % rel
            )
    if not shipped:
        return errors + ["no shipped files found: the release hash would be empty"]
    contents = {rel: (ROOT / rel).read_bytes() for rel in shipped[:60]}
    contents["probe/new-file.txt"] = b"new"
    names = [rel for rel in shipped[:60]]

    def make(overrides=None, drop=None, add=False):
        use = names + (["probe/new-file.txt"] if add else [])
        use = [rel for rel in use if rel != drop]
        return release.digest(use, lambda rel: (overrides or {}).get(rel, contents[rel]))

    base = make()
    if base != make():
        errors.append("the release is not repeatable for the same files")
    first = names[0]
    if make({first: contents[first] + b" "}) == base:
        errors.append("changing %s does not change the release" % first)
    if make(drop=first) == base:
        errors.append("removing %s does not change the release" % first)
    if make(add=True) == base:
        errors.append("adding a file does not change the release")
    source = read("apps/core/sw.js")
    if '"__RELEASE__"' not in source or '["__PRECACHE__"]' not in source:
        errors.append("apps/core/sw.js lost its placeholders: the release is put in at serve time")
    for rel in ("apps/core/sw.js", "apps/core/release.py", "apps/core/installable.py"):
        if HAND_WRITTEN.search(read(rel)):
            errors.append("%s writes a release by hand" % rel)
    if "/" not in release.PAST_ADDRESSES or "/manifest.webmanifest" not in release.PAST_ADDRESSES:
        errors.append("release.PAST_ADDRESSES must keep every address a saved copy used")
    return errors
