"""Picks the image the pre-migrate backup job runs: the serving image while the registry still holds it, else the newly built one (deploy.yml)."""
# Usage: python3 -I scripts/pick_backup_image.py SERVING_IMAGE NEW_IMAGE
# Prints the chosen image on stdout. Prints a ::warning:: line on stderr when it falls back to the new image.
# Reads only (gcloud artifacts docker images describe). A tag or a digest reference is described the same way.
# Exits 1 when the check fails for any reason other than "not found" (denied, network, bad name): the deploy stops as before.

import subprocess
import sys

NOT_FOUND = ("NOT_FOUND", "was not found", "not found")


class CheckFailed(Exception):
    """The registry could not tell whether the image exists."""


def gcloud_image_exists(image):
    """True when the registry has the image, False when it says not found; anything else raises CheckFailed."""
    done = subprocess.run(  # noqa: S603, S607 (fixed command; the one argument is an image name)
        [
            "gcloud",
            "artifacts",
            "docker",
            "images",
            "describe",
            image,
            "--format=value(image_summary.digest)",
        ],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=120,
    )
    if done.returncode == 0:
        return True
    message = done.stderr.strip()
    if any(marker in message for marker in NOT_FOUND) and "PERMISSION_DENIED" not in message:
        return False
    raise CheckFailed((message.splitlines() or ["no message"])[-1][:200])


def pick(serving, new, exists=None):
    """(image to run the backup with, warning or None)."""
    if (exists or gcloud_image_exists)(serving):
        return serving, None
    return new, (
        f"The image serving now ({serving.rsplit(':', 1)[-1][:19]}) is no longer in the registry, "
        "so the backup runs from the newly built image instead. The database still has the previous "
        "schema at this point, so a failure here is a backup problem to look at, not a reason to skip the backup."
    )


def main(argv):
    if len(argv) != 3 or not all(argv[1:]):
        print("usage: pick_backup_image.py SERVING_IMAGE NEW_IMAGE", file=sys.stderr)
        return 2
    try:
        image, warning = pick(argv[1], argv[2])
    except CheckFailed as error:
        print(
            f"::error::Could not check that the serving image is still in the registry: {error}",
            file=sys.stderr,
        )
        return 1
    if warning:
        print(f"::warning::{warning}", file=sys.stderr)
    print(image)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
