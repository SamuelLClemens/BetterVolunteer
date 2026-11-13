"""A fake gcloud for the picture tests: buckets are folders under $FAKE_GCS, and only the four calls the split makes are answered (storage ls, cp, objects describe, buckets describe); every call is logged."""

import hashlib
import json
import os
import shutil
import sys
import zlib
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(os.environ["FAKE_GCS"])
args = sys.argv[1:]
with open(ROOT / "calls.log", "a") as log:
    log.write(" ".join(args) + "\n")


def path(uri):
    return ROOT / uri.removeprefix("gs://")


if args[:2] == ["storage", "ls"]:
    folder = path(args[2])
    names = sorted(p for p in folder.glob("*") if p.is_file()) if folder.is_dir() else []
    if not names:
        sys.exit("ERROR: One or more URLs matched no objects.")
    print("\n".join("gs://" + str(p.relative_to(ROOT)) for p in names))
elif args[:2] == ["storage", "cp"]:
    target = path(args[3])
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path(args[2]), target)
elif args[:3] == ["storage", "objects", "describe"]:
    file = path(args[3])
    data = file.read_bytes()
    made = datetime.fromtimestamp(file.stat().st_mtime, tz=UTC).strftime("%Y-%m-%dT%H:%M:%S+0000")
    print(json.dumps({
        "size": len(data),
        "creation_time": made,
        "crc32c_hash": str(zlib.crc32(data)),
        "md5_hash": hashlib.md5(data).hexdigest(),  # noqa: S324
    }))  # fmt: skip
elif args[:3] == ["storage", "buckets", "describe"]:
    public = (path(args[3]) / ".public").exists()
    print(json.dumps({"public_access_prevention": "inherited" if public else "enforced"}))
else:
    sys.exit("unexpected call: " + " ".join(args))
