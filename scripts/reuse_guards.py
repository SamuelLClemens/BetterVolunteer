#!/usr/bin/env python3
"""Decides whether a push to main may reuse the green guards run of the pull request that was merged (BV-CI3, docs/OPS.md, Actions minutes)."""
# Usage: python3 scripts/reuse_guards.py
# Environment (guards.yml passes it): GITHUB_SHA (the new head of main), GITHUB_REPOSITORY, GH_TOKEN; the runner sets GITHUB_OUTPUT and
# GITHUB_STEP_SUMMARY. Writes reused=true or reused=false to GITHUB_OUTPUT and always exits 0: any doubt is reused=false, and the full guards
# then run on the push exactly as before. The deploy gate (scripts/deploy_plan.py) is untouched: it still needs a successful `guards` push run.
# Reuse needs all of these, each read from the GitHub API (no checkout of the pull request):
#   1. The head commit is the squash, merge or rebase result of one merged pull request (the API lists it for the commit).
#   2. The newest guards run of that pull request's final head commit is completed and successful.
#   3. The pull request's final head contains the commit main was on before the merge (compare status ahead or identical), so the merge commit
#      the pull request run tested had the same files as the head, and
#   4. the git tree of that final head equals the git tree of main's new head: the same files, byte for byte, were tested and are now deployed.
# A branch that was behind main, a red or missing run, a direct push, a rebase that changed files, or an API error all fall back to the full run.

import json
import os
import subprocess
import sys

DOUBT = (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError)


def api(path, **fields):
    """The JSON the GitHub API returns for a path (a GET with query fields). A failure raises OSError with the last line of gh's own error."""
    cmd = ["gh", "api", "-X", "GET", path]
    for key, value in fields.items():
        cmd += ["-f", "%s=%s" % (key, value)]
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if done.returncode:
        words = done.stderr.strip().splitlines() or ["exit status %d" % done.returncode]
        raise OSError(words[-1][:200])
    return json.loads(done.stdout)


def judge(repo, head, read=api):
    """(reuse, one line that says why) for the new head of main. `read` is the API call, replaced in tests."""
    try:
        commit = read("repos/%s/commits/%s" % (repo, head))
        pulls = [
            p
            for p in read("repos/%s/commits/%s/pulls" % (repo, head))
            if p.get("merged_at") and p.get("merge_commit_sha") == head
        ]
        if len(pulls) != 1:
            return False, "%s is not the merge result of exactly one pull request." % head[:7]
        pull = pulls[0]
        final = pull["head"]["sha"]
        runs = read(
            "repos/%s/actions/workflows/guards.yml/runs" % repo,
            head_sha=final,
            event="pull_request",
            per_page=10,
        )["workflow_runs"]
        if not runs:
            return False, "Pull request %d has no guards run on %s." % (pull["number"], final[:7])
        run = max(runs, key=lambda item: item["id"])
        if run["status"] != "completed" or run["conclusion"] != "success":
            return False, "The newest guards run on %s is %s." % (
                final[:7],
                run["conclusion"] or run["status"],
            )
        before = commit["parents"][0]["sha"]
        status = read("repos/%s/compare/%s...%s" % (repo, before, final))["status"]
        if status not in ("ahead", "identical"):
            return False, "Pull request %d was %s main when it merged." % (pull["number"], status)
        tree_main = commit["commit"]["tree"]["sha"]
        tree_final = read("repos/%s/git/commits/%s" % (repo, final))["tree"]["sha"]
    except DOUBT as exc:
        return False, "The pull request run could not be read (%s)." % exc
    if tree_main != tree_final:
        return False, "The files of %s differ from the tested head %s." % (head[:7], final[:7])
    return True, "Pull request %d: guards run %d was green on files identical to %s." % (
        pull["number"],
        run["id"],
        head[:7],
    )


def main():
    reuse, why = judge(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_SHA"])
    print(("Reusing the pull request run: " if reuse else "Running the full guards: ") + why)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
            handle.write("reused=%s\n" % ("true" if reuse else "false"))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write("### Guards on main\n- %s\n" % why)
    return 0


if __name__ == "__main__":
    sys.exit(main())
