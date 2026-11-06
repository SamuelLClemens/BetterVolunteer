"""TEMPORARY reader for the `xffdiag` lines (apps/core/xff_diagnostic.py): sets each instance's own counts beside Cloud Run's count of visitors; prints counts only, never an address."""
# Usage: uv run python scripts/xff_counts.py [--project ID] [--service NAME] [--freshness 6h] [--limit N]
# Needs `gcloud` signed in with read access to the logs (it lives in ~/google-cloud-sdk/bin, not on PATH).
# For each instance and front door (main name, run.app, ...) the last `xffdiag` line says how many requests it counted (seen) and
# how many DISTINCT values sat at each place counted from the end of X-Forwarded-For (d1 last, d2 one before it, d3 two before it).
# Cloud Run's request log says how many distinct real visitors (`httpRequest.remoteIp`) the same instance and front door served.
# The place whose d-number matches that visitor count is the visitor: that place is ALLAUTH_TRUSTED_PROXY_COUNT.

import argparse
import json
import os
import re
import subprocess
from collections import Counter
from datetime import datetime, timedelta
from urllib.parse import urlsplit

GCLOUD = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")
FIELD = re.compile(r"(\w+)=(\S+)")
SKIP = ("/static/", "/health")
# A fresh instance takes 5 to 8 s to boot after Cloud Run receives its first request, so the diagnostic's clock starts that much later
# than the request log's first entry; a margin of 5 s left that first request out of the visitor count (measured 2026-11-06).
MARGIN = 30


def read(project, flt, limit, freshness=None):
    cmd = [GCLOUD, "logging", "read", flt, f"--project={project}", f"--limit={limit}"]
    cmd += [f"--freshness={freshness}"] if freshness else []
    done = subprocess.run([*cmd, "--format=json"], capture_output=True, text=True, check=True)
    return json.loads(done.stdout)


def parse(entry):
    """One `xffdiag` log entry as numbers and words, or None for any other line."""
    text = entry.get("textPayload") or ""
    if not text.startswith("xffdiag "):
        return None
    fields = dict(FIELD.findall(text))
    for name in ("n", "seen", "up", "d1", "d2", "d3"):
        fields[name] = int(fields[name])
    fields["at"] = datetime.fromisoformat(entry["timestamp"])
    fields["instance"] = (entry.get("labels") or {}).get("instanceId", "")
    return fields


def host_class(entry):
    """Which front door a request-log entry came through (the same names the diagnostic uses)."""
    host = urlsplit((entry.get("httpRequest") or {}).get("requestUrl", "")).hostname or ""
    if host.endswith(".run.app"):
        return "runapp"
    if host == "bettervolunteer.org":
        return "main"
    return "www" if host.startswith("www.") else "other"


def is_page(entry):
    """False for the requests the diagnostic does not count (static files and the health check)."""
    url = (entry.get("httpRequest") or {}).get("requestUrl", "")
    return not ("/" + url.split("//", 1)[-1].partition("/")[2]).startswith(SKIP)


def served(requests, instance, host, line):
    """The page requests the request log shows this instance answering through this front door, from its boot up to the line."""
    start = line["at"] - timedelta(seconds=line["up"] + MARGIN)
    return [
        r
        for r in requests
        if (r.get("labels") or {}).get("instanceId") == instance
        and host_class(r) == host
        and start <= datetime.fromisoformat(r["timestamp"]) <= line["at"]
        and is_page(r)
    ]


def position(d, visitors):
    """Which place from the end of the header tracks the visitors: the first d-number within 10% (at least 1) of them."""
    if not any(d):
        return "no header seen"
    for place, value in enumerate(d, start=1):
        if abs(value - visitors) <= max(1, visitors // 10):
            return f"place {place} (ALLAUTH_TRUSTED_PROXY_COUNT = {place})"
    return "none of the three places"


def shapes(lines):
    table = {}
    for line in lines:
        key = " ".join(f"{k}={line[k]}" for k in ("host", "n", "rem", "eq", "k"))
        first, last = table.get(key, (line["at"], line["at"]))
        table[key] = (min(first, line["at"]), max(last, line["at"]))
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default="bettervolunteer-prod-4817")
    parser.add_argument("--service", default="bv-web")
    parser.add_argument("--freshness", default="6h")
    parser.add_argument("--limit", type=int, default=3000)
    args = parser.parse_args()
    base = f'resource.type="cloud_run_revision" AND resource.labels.service_name="{args.service}"'
    name = f"projects/{args.project}/logs/run.googleapis.com%2F"
    raw = read(
        args.project,
        f'{base} AND logName="{name}stderr" AND textPayload:"xffdiag"',
        args.limit,
        args.freshness,
    )
    lines = sorted(filter(None, map(parse, raw)), key=lambda line: line["at"])
    print(f"xffdiag lines: {len(lines)}")
    if not lines:
        print("none yet: the diagnostic is not deployed, or no request has arrived since")
        return
    print(
        "shapes seen (host, entries, REMOTE_ADDR kind, last entry equals REMOTE_ADDR, kinds last to first):"
    )
    for key, (first, last) in sorted(shapes(lines).items()):
        print(f"  {key}   {first:%m-%d %H:%M} to {last:%m-%d %H:%M}")
    last_of = {}
    for line in lines:
        last_of[(line["instance"], line["host"])] = line
    begin = min(line["at"] - timedelta(seconds=line["up"] + MARGIN) for line in last_of.values())
    window = f'timestamp>="{begin.isoformat()}" AND timestamp<="{max(line["at"] for line in lines).isoformat()}"'
    requests = read(args.project, f'{base} AND logName="{name}requests" AND {window}', 10000)
    if len(requests) >= 10000:
        print("WARNING: the request log hit its limit, so the visitor counts below are too low")
    print(
        "per instance and front door: its own counts, then Cloud Run's request log over the same time (N requests, R distinct visitors)"
    )
    for (instance, host), line in last_of.items():
        mine = served(requests, instance, host, line)
        visitors = len({(r.get("httpRequest") or {}).get("remoteIp") for r in mine})
        d = (line["d1"], line["d2"], line["d3"])
        print(
            f"  {instance[:6]} {host} seen={line['seen']} d1={d[0]} d2={d[1]} d3={d[2]} | N={len(mine)} R={visitors} -> {position(d, visitors)}"
        )
    print("hosts of the lines:", dict(Counter(line["host"] for line in lines)))


if __name__ == "__main__":
    main()
