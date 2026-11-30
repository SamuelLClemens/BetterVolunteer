"""Reads `gcloud run services describe --format=json` on standard input for the deploy's smoke-before-traffic steps (SR3): `url TAG` prints the address and the revision of a tagged revision, `serving REVISION` succeeds only when that revision takes all the traffic."""
# Usage: gcloud run services describe SERVICE --region R --format=json | python3 -I scripts/tagged_revision.py url TAG
#        gcloud run services describe SERVICE --region R --format=json | python3 -I scripts/tagged_revision.py serving REVISION
# Standard library only, no network: it only reads what gcloud printed (docs/OPS.md, How a deploy works).

import json
import sys


def traffic(service):
    return service.get("status", {}).get("traffic", []) or []


def tagged(service, tag):
    """(address, revision) of the revision that carries `tag`, or None when no entry has it."""
    for entry in traffic(service):
        if entry.get("tag") == tag and entry.get("url") and entry.get("revisionName"):
            return entry["url"], entry["revisionName"]
    return None


def share(service, revision):
    """The percent of the traffic that goes to `revision` (a revision pinned and also reached through 'latest' counts once each)."""
    return sum(
        int(entry.get("percent", 0) or 0)
        for entry in traffic(service)
        if entry.get("revisionName") == revision
    )


def main(argv):
    if len(argv) != 3 or argv[1] not in ("url", "serving"):
        print("usage: tagged_revision.py url TAG | serving REVISION", file=sys.stderr)
        return 2
    try:
        service = json.load(sys.stdin)
    except ValueError:
        print("standard input is not the JSON of `gcloud run services describe`", file=sys.stderr)
        return 2
    if argv[1] == "url":
        found = tagged(service, argv[2])
        if not found:
            print("no revision carries the tag %s" % argv[2], file=sys.stderr)
            return 1
        print("%s %s" % found)
        return 0
    percent = share(service, argv[2])
    print("%s takes %d%% of the traffic" % (argv[2], percent))
    return 0 if percent == 100 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
