"""Prints the image of the revision that receives the traffic of a Cloud Run service now (slice SR2, docs/OPS.md, Which image the jobs run)."""
# Usage: python3 -I scripts/serving_image.py SERVICE REGION [PROJECT]
# Reads only (gcloud run services describe, gcloud run revisions describe). It is NOT the service template: after a deploy that sends no traffic (SR3) the template is the newest revision, which may have failed its smoke test and never served.
# Exits 1 and prints nothing to stdout when the service has no single revision with traffic, or when that revision is not a bv-web image of this project's registry.

import json
import re
import subprocess
import sys

REGISTRY = re.compile(
    r"^europe-west1-docker\.pkg\.dev/[a-z0-9-]+/[a-z0-9-]+/bv-web[:@][A-Za-z0-9:._-]+$"
)


def run_json(args):
    done = subprocess.run(
        ["gcloud", *args, "--format=json"],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=120,
    )  # noqa: S603, S607
    if done.returncode:
        raise RuntimeError(
            "gcloud failed: " + (done.stderr.strip().splitlines() or ["no message"])[-1][:200]
        )
    return json.loads(done.stdout)


def revision_with_traffic(service):
    """The one revision that holds traffic; a tagged test address (0 percent) never counts."""
    holders = [
        t
        for t in service.get("status", {}).get("traffic", [])
        if t.get("percent", 0) > 0 and t.get("revisionName")
    ]
    if len(holders) != 1 or holders[0]["percent"] != 100:
        raise RuntimeError(
            "expected exactly one revision with all the traffic, found %d (a split)" % len(holders)
        )
    return holders[0]["revisionName"]


def image_of(revision):
    return revision["spec"]["containers"][0]["image"]


def serving_image(service_name, region, project=None):
    extra = ["--project", project] if project else []
    service = run_json(["run", "services", "describe", service_name, "--region", region, *extra])
    name = revision_with_traffic(service)
    image = image_of(run_json(["run", "revisions", "describe", name, "--region", region, *extra]))
    if not REGISTRY.match(image):
        raise RuntimeError(
            "the serving revision does not run a bv-web image of this project's registry"
        )
    return image


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        return 2
    try:
        print(serving_image(*argv))
    except (
        RuntimeError,
        KeyError,
        IndexError,
        json.JSONDecodeError,
        subprocess.SubprocessError,
        OSError,
    ) as problem:
        print("serving_image: %s" % problem, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
