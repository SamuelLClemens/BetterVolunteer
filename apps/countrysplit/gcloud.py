"""One small door to the gcloud command line for the split (CS3): list, copy and describe storage objects. The binary is found on PATH, then at ~/google-cloud-sdk/bin, or named by the variable GCLOUD_BIN; an error shows gcloud's first line only."""

import json
import os
import shutil
import subprocess
from pathlib import Path

from django.core.management.base import CommandError


def binary():
    named = os.environ.get("GCLOUD_BIN", "")
    if named:
        return named
    found = shutil.which("gcloud")
    if found:
        return found
    home = Path.home() / "google-cloud-sdk" / "bin" / "gcloud"
    if home.is_file():
        return str(home)
    raise CommandError(
        'gcloud was not found: run export PATH="$HOME/google-cloud-sdk/bin:$PATH" first'
    )


def run(*args):
    done = subprocess.run([binary(), *args], capture_output=True, text=True, check=False)  # noqa: S603
    if done.returncode != 0:
        first = (done.stderr.strip().splitlines() or ["no message"])[0][:200]
        raise CommandError(f"gcloud {' '.join(args[:3])} failed: {first}")
    return done.stdout


def names(uri):
    """Object addresses under a bucket path (empty when there are none)."""
    try:
        return {line.strip() for line in run("storage", "ls", uri).splitlines() if line.strip()}
    except CommandError as error:
        if "not found" in str(error).lower() or "matched no objects" in str(error).lower():
            return set()
        raise


def describe(uri, bucket=False):
    kind = "buckets" if bucket else "objects"
    return json.loads(run("storage", kind, "describe", uri, "--format=json"))


def pick(info, *names_):
    for name in names_:
        if info.get(name) not in (None, ""):
            return info[name]
    return None


def fingerprint(info):
    """(size, crc32c, md5) of an object as gcloud reports it."""
    size = pick(info, "size", "Content-Length")
    return (
        int(size) if size is not None else None,
        pick(info, "crc32c_hash", "crc32c", "crc32cHash"),
        pick(info, "md5_hash", "md5Hash", "md5"),
    )
