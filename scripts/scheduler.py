"""Renders the Cloud Scheduler job definitions of scripts/scheduler/schedule.json for each country (slice SR2, docs/OPS.md, Scheduled jobs and the restore drill)."""
# Usage: python3 -I scripts/scheduler.py list [--il]            (one line per Scheduler job: name, cron, Cloud Run job, override)
#        python3 -I scripts/scheduler.py render NAME [--il]     (the HTTP request of one Scheduler job as JSON)
#        python3 -I scripts/scheduler.py check                  (exits 1 if a name or schedule is wrong)
# Cloud Scheduler calls the Cloud Run Admin API (jobs/<name>:run) as the bv-scheduler service account; it holds no password and no address.
# --il adds the Israeli instance (the same names with the bv-il prefix); without it the list is the United States alone.

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import country_matrix  # noqa: E402  (one definition of every Cloud Run job name)

SCHEDULE = HERE / "scheduler" / "schedule.json"
NAME = re.compile(r"^[a-z0-9-]+$")
CRON = re.compile(r"^[0-9*/,-]+( [0-9*/,-]+){4}$")


def load():
    return json.loads(SCHEDULE.read_text(encoding="utf-8"))


def legs(il=False):
    """(country, prefix, Cloud Run job names) for the United States, and Israel when asked."""
    out = []
    for country, prefix, service in [("US", "bv", "bv-web")] + (
        [("IL", "bv-il", "bv-web-il")] if il else []
    ):
        names = country_matrix.names(prefix, service)
        names["drill_job"] = (
            "%s-restore-drill" % prefix
        )  # made by scripts/drill-setup.sh, never by a deploy
        out.append((country, prefix, names))
    return out


def jobs(il=False):
    """Every Scheduler job as a dict: name, cron, the Cloud Run job it starts and the argument override (or None)."""
    data = load()
    out = []
    for country, prefix, names in legs(il):
        for entry in data["jobs"]:
            out.append(
                {
                    "name": "%s-sched-%s" % (prefix, entry["kind"]),
                    "country": country,
                    "kind": entry["kind"],
                    "cron": entry["cron"],
                    "cloud_run_job": names[entry["cloud_run_job"]],
                    "args": entry["args"],
                }
            )
    return out


def uri(job, project, region):
    return "https://run.googleapis.com/v2/projects/%s/locations/%s/jobs/%s:run" % (
        project,
        region,
        job["cloud_run_job"],
    )


def body(job):
    """The request body: empty, or the container-arguments override."""
    if not job["args"]:
        return "{}"
    return json.dumps(
        {"overrides": {"containerOverrides": [{"args": job["args"]}]}}, separators=(",", ":")
    )


def check(il=True):
    problems = []
    seen = set()
    for job in jobs(il):
        for field in ("name", "cloud_run_job"):
            if not NAME.match(job[field]):
                problems.append("%s: %s is not a plain name" % (job["name"], field))
        if not CRON.match(job["cron"]):
            problems.append("%s: cron %r is not five fields" % (job["name"], job["cron"]))
        if job["name"] in seen:
            problems.append("%s appears twice" % job["name"])
        seen.add(job["name"])
        if job["args"] and any(not isinstance(a, str) or "," in a for a in job["args"]):
            problems.append("%s: an argument is not a plain string (no commas)" % job["name"])
    return problems


def main(argv):
    il = "--il" in argv
    args = [a for a in argv if a != "--il"]
    command = args[0] if args else ""
    if command == "list":
        for job in jobs(il):
            print(
                "%s\t%s\t%s\t%s"
                % (
                    job["name"],
                    job["cron"],
                    job["cloud_run_job"],
                    ",".join(job["args"] or []) or "-",
                )
            )
        return 0
    if command == "render" and len(args) == 2:
        found = [job for job in jobs(il) if job["name"] == args[1]]
        if not found:
            print("unknown scheduler job %s" % args[1], file=sys.stderr)
            return 2
        print(json.dumps({**found[0], "body": body(found[0])}, indent=2))
        return 0
    if command == "check":
        problems = check()
        for line in problems:
            print(line, file=sys.stderr)
        print(
            "scheduler: %d jobs, %s"
            % (len(jobs(True)), "ok" if not problems else "%d problems" % len(problems))
        )
        return 1 if problems else 0
    print(
        __doc__.strip().splitlines()[0]
        + "\n"
        + "\n".join(line[2:] for line in open(__file__).read().splitlines()[1:4]),
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
