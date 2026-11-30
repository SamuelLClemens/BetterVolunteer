"""The release identity (slice F1): one short version derived from the contents of every file that ships, so it changes whenever a shipped file does and nobody ever bumps it by hand. Pure standard library, so scripts/check.py can load it without Django."""

import hashlib
import json
from functools import cache
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
# What a release is made of, as globs from the repository root: page templates, static files (app and shared), the service worker source and the language catalogues (.po, because .mo files are compiled at build time).
SHIPPED_GLOBS = (
    "apps/*/static/**/*",
    "apps/*/templates/**/*",
    "apps/*/locale/*/LC_MESSAGES/*.po",
    "apps/core/sw.js",
    "static/**/*",
)
SKIP_PARTS = ("__pycache__",)
SKIP_NAMES = (".DS_Store",)
# The production image has no top-level static/ folder; collectstatic leaves a manifest of content hashes of those files instead.
STATIC_MANIFEST = "staticfiles/staticfiles.json"
# Every address an installed copy may have been saved under or fetch from. Each must still answer (apps/core/tests/test_f1_release.py).
PAST_ADDRESSES = ("/", "/manifest.webmanifest")


def shipped_files(base=BASE):
    """Sorted repository-relative paths of every shipped file that exists under `base`."""
    found = set()
    for pattern in SHIPPED_GLOBS:
        for path in base.glob(pattern):
            if not path.is_file() or path.name in SKIP_NAMES:
                continue
            if any(part in SKIP_PARTS for part in path.parts):
                continue
            found.add(path.relative_to(base).as_posix())
    manifest = base / STATIC_MANIFEST
    if manifest.is_file():
        found.add(STATIC_MANIFEST)
    return sorted(found)


def digest(files, read):
    """The version of a set of files: `read(path)` gives their bytes. A new, removed or changed file changes it."""
    hasher = hashlib.sha256()
    for rel in sorted(files):
        hasher.update(rel.encode() + b"\0")
        hasher.update(hashlib.sha256(read(rel)).digest())
    return hasher.hexdigest()[:10]


@cache
def version():
    """This deploy's release, computed once per process from the files on disk."""
    return digest(shipped_files(), lambda rel: (BASE / rel).read_bytes())


def service_worker_source(precache, release=None):
    """sw.js with this release and the list of files to keep for offline use put in (the source holds only placeholders)."""
    source = (Path(__file__).parent / "sw.js").read_text(encoding="utf-8")
    listed = json.dumps(sorted(set(precache)))
    return source.replace("__RELEASE__", release or version()).replace('["__PRECACHE__"]', listed)
