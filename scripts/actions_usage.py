#!/usr/bin/env python3
"""Month-to-date GitHub Actions minutes for one repository (read-only, uses the gh CLI login).

Usage: python3 -I actions_usage.py OWNER/REPO [SINCE_YYYY-MM-DD]

Each job is rounded up to whole minutes and multiplied by the standard-runner factor
(Linux 1, Windows 2, macOS 10). Self-hosted runners are reported but not billed.
Larger (paid) runners are not distinguished; treat the result as an estimate.
Adds job and step breakdowns, pull request runs by branch prefix, and the minutes
spent on pull request commits that a newer commit replaced.
"""

import json
import math
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone


def gh_lines(path, *extra):
    proc = subprocess.run(
        ["gh", "api", "-X", "GET", path, "--paginate", *extra],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise SystemExit("gh api failed for %s: %s" % (path, proc.stderr.strip()[:200]))
    return [json.loads(x) for x in proc.stdout.splitlines() if x.strip()]


def parse(ts):
    # timezone.utc, not datetime.UTC: this runs on the system python3, which is 3.9 on this Mac (UTC needs 3.11)
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)  # noqa: UP017


def span(start, end):
    return (parse(end) - parse(start)).total_seconds()


def kind(job):
    labels = [str(x).lower() for x in (job.get("labels") or [])]
    if "self-hosted" in labels:
        return "self-hosted", 0
    joined = " ".join(labels)
    if "macos" in joined:
        return "macos", 10
    if "windows" in joined:
        return "windows", 2
    return "linux", 1


def minutes(job):
    if not job.get("runner_id"):
        return 0  # the job never started (for example, refused for billing)
    start, end = job.get("started_at"), job.get("completed_at")
    if not start or not end:
        return 0
    return max(0, int(math.ceil(span(start, end) / 60.0)))


def main():
    repo = sys.argv[1]
    since = sys.argv[2] if len(sys.argv) > 2 else datetime.now(timezone.utc).strftime("%Y-%m-01")  # noqa: UP017
    runs = gh_lines(
        "repos/%s/actions/runs" % repo,
        "-f",
        "created=>=" + since,
        "-f",
        "per_page=100",
        "--jq",
        ".workflow_runs[] | @json",
    )

    def jobs_of(run):
        return run, gh_lines(
            "repos/%s/actions/runs/%s/jobs" % (repo, run["id"]),
            "-f",
            "per_page=100",
            "-f",
            "filter=all",
            "--jq",
            ".jobs[] | @json",
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(jobs_of, runs))

    raw_by_os = defaultdict(int)
    billed_total = 0
    by_workflow = defaultdict(lambda: [0, 0, 0])
    by_event = defaultdict(lambda: [0, 0])
    by_day = defaultdict(int)
    by_branch = defaultdict(int)
    by_prefix = defaultdict(int)
    by_outcome = defaultdict(int)
    by_job = defaultdict(lambda: [0, 0])
    by_step = defaultdict(lambda: [0, 0.0])
    run_billed_of = {}
    jobs_of_run = {}
    pr_runs = defaultdict(list)
    pair_events = defaultdict(set)
    pair_billed = defaultdict(int)
    job_count = 0

    for run, jobs in results:
        wf = run.get("name") or run.get("path") or "?"
        ev = run.get("event") or "?"
        sha = run.get("head_sha")
        branch = run.get("head_branch") or "?"
        run_billed = 0
        for job in jobs:
            job_count += 1
            os_name, factor = kind(job)
            mins = minutes(job)
            raw_by_os[os_name] += mins
            charge = mins * factor
            run_billed += charge
            jname = job.get("name") or "?"
            by_job[(wf, jname)][0] += 1
            by_job[(wf, jname)][1] += charge
            for step in job.get("steps") or []:
                if step.get("started_at") and step.get("completed_at"):
                    key = (wf, jname, step.get("name") or "?")
                    by_step[key][0] += 1
                    by_step[key][1] += span(step["started_at"], step["completed_at"])
            if charge and job.get("started_at"):
                by_day[job["started_at"][:10]] += charge
        run_billed_of[run["id"]] = run_billed
        jobs_of_run[run["id"]] = jobs
        billed_total += run_billed
        by_workflow[wf][0] += 1
        by_workflow[wf][1] += len(jobs)
        by_workflow[wf][2] += run_billed
        by_event[ev][0] += 1
        by_event[ev][1] += run_billed
        by_branch[branch] += run_billed
        by_outcome[run.get("conclusion") or run.get("status") or "?"] += run_billed
        pair_events[(wf, sha)].add(ev)
        pair_billed[(wf, sha, ev)] += run_billed
        if ev == "pull_request":
            by_prefix[branch.split("/")[0] if "/" in branch else branch] += run_billed
            pr_runs[branch].append(run)

    waste = 0
    pairs = 0
    for (wf, sha), events in pair_events.items():
        if "push" in events and "pull_request" in events:
            pairs += 1
            waste += min(pair_billed[(wf, sha, "push")], pair_billed[(wf, sha, "pull_request")])

    superseded = 0
    cancel_saving = 0.0
    for items in pr_runs.values():
        items.sort(key=lambda r: r["created_at"])
        final_sha = items[-1]["head_sha"]
        for i, run in enumerate(items[:-1]):
            if run["head_sha"] != final_sha:
                superseded += run_billed_of[run["id"]]
            nxt = items[i + 1]
            if nxt["head_sha"] == run["head_sha"]:
                continue
            for job in jobs_of_run[run["id"]]:
                if job.get("runner_id") and job.get("started_at") and job.get("completed_at"):
                    stop_at = max(parse(nxt["created_at"]), parse(job["started_at"]))
                    cancel_saving += (
                        max(0.0, (parse(job["completed_at"]) - stop_at).total_seconds()) / 60.0
                    )

    print("Repository: %s   since %s (UTC)" % (repo, since))
    print("Workflow runs: %d   jobs: %d" % (len(runs), job_count))
    print(
        "Raw minutes by runner type: "
        + ", ".join("%s %d" % (k, v) for k, v in sorted(raw_by_os.items()))
    )
    print("Billed minutes (with multipliers): %d" % billed_total)
    print(
        "Duplicate push + pull_request runs on one commit: %d pairs, about %d minutes"
        % (pairs, waste)
    )
    print(
        "Pull request runs on commits a newer commit replaced: %d minutes; a cancel-in-progress rule would have saved about %d of them"
        % (superseded, cancel_saving)
    )
    print()
    print("By workflow (runs, jobs, billed minutes):")
    for name, (r, j, b) in sorted(by_workflow.items(), key=lambda kv: -kv[1][2]):
        print("  %-34s %5d %5d %7d" % (name[:34], r, j, b))
    print("By job (jobs, billed minutes, average minutes):")
    for (wf, jname), (n, b) in sorted(by_job.items(), key=lambda kv: -kv[1][1]):
        print("  %-12s %-28s %5d %7d %6.1f" % (wf[:12], jname[:28], n, b, (b / n) if n else 0))
    print("Top 14 steps by total time (count, total minutes, average seconds):")
    for (wf, jname, sname), (n, secs) in sorted(by_step.items(), key=lambda kv: -kv[1][1])[:14]:
        print(
            "  %-10s %-14s %-34s %4d %7.0f %6.0f"
            % (wf[:10], jname[:14], sname[:34], n, secs / 60.0, secs / n)
        )
    print("By trigger event (runs, billed minutes):")
    for name, (r, b) in sorted(by_event.items(), key=lambda kv: -kv[1][1]):
        print("  %-20s %5d %7d" % (name, r, b))
    print("Pull request runs by branch prefix (billed minutes):")
    for name, b in sorted(by_prefix.items(), key=lambda kv: -kv[1]):
        print("  %-20s %7d" % (name, b))
    print("By run outcome (billed minutes):")
    for name, b in sorted(by_outcome.items(), key=lambda kv: -kv[1]):
        print("  %-20s %7d" % (name, b))
    print("By day (billed minutes, cumulative):")
    running = 0
    for day in sorted(by_day):
        running += by_day[day]
        print("  %s %6d %7d" % (day, by_day[day], running))
    print("Top 8 branches (billed minutes):")
    for name, b in sorted(by_branch.items(), key=lambda kv: -kv[1])[:8]:
        print("  %-46s %6d" % (name[:46], b))


if __name__ == "__main__":
    main()
