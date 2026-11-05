"""Counts how many distinct visitor addresses the app sees and how many Cloud Run saw, from recent `bv-web` logs; prints numbers only, never an address."""
# Usage: uv run python scripts/client_counts.py [--project ID] [--service NAME] [--limit N] [--freshness 7d]
# Needs `gcloud` signed in with read access to the logs (it lives in ~/google-cloud-sdk/bin, not on PATH).
# App side: the first field of gunicorn's access-log line is REMOTE_ADDR, the address the app itself sees.
# Cloud Run side: the request log's `httpRequest.remoteIp` is the real client. Behind Cloud Run the app side is ONE proxy address.

import argparse
import ipaddress
import json
import os
import subprocess
from collections import Counter

GCLOUD = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")


def read_log(project, service, log, limit, freshness):
    flt = (
        'resource.type="cloud_run_revision" AND resource.labels.service_name="%s" '
        'AND logName="projects/%s/logs/run.googleapis.com%%2F%s"' % (service, project, log)
    )
    cmd = [GCLOUD, "logging", "read", flt, f"--project={project}", f"--freshness={freshness}"]
    done = subprocess.run(
        [*cmd, f"--limit={limit}", "--format=json"], capture_output=True, text=True, check=True
    )
    return json.loads(done.stdout)


def kind(value):
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return "not an address"
    for name in ("is_link_local", "is_private", "is_loopback"):
        if getattr(ip, name):
            return name[3:].replace("_", "-")
    return f"public IPv{ip.version}"


def summary(label, values, entries):
    counts = Counter(values)
    print(f"{label}: {len(values)} of {len(entries)} entries, {len(counts)} distinct")
    print("  by kind:", dict(Counter(kind(v) for v in counts)))
    print("  busiest five (requests each):", sorted(counts.values(), reverse=True)[:5])
    stamps = sorted(e.get("timestamp", "")[:19] for e in entries)
    print(
        "  window (UTC):", stamps[0] if stamps else "none", "to", stamps[-1] if stamps else "none"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default="bettervolunteer-prod-4817")
    parser.add_argument("--service", default="bv-web")
    parser.add_argument("--limit", type=int, default=5000)
    parser.add_argument("--freshness", default="7d")
    args = parser.parse_args()
    app = read_log(args.project, args.service, "stdout", args.limit, args.freshness)
    lines = [(e.get("textPayload") or "") for e in app]
    firsts = [
        t.split(" ", 1)[0] for t in lines if '"' in t and " HTTP/" in t
    ]  # gunicorn access lines only
    summary("App (gunicorn REMOTE_ADDR)", firsts, app)
    cloud = read_log(args.project, args.service, "requests", args.limit, args.freshness)
    ips = [(e.get("httpRequest") or {}).get("remoteIp") for e in cloud]
    summary("Cloud Run request log (httpRequest.remoteIp)", [v for v in ips if v], cloud)


if __name__ == "__main__":
    main()
