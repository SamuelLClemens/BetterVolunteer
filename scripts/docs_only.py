#!/usr/bin/env python3
"""Tells the CI workflows whether a change touched only docs: the fast path of guards.yml and the deploy skip of deploy.yml (docs/OPS.md, Actions minutes)."""
# Usage: python3 scripts/docs_only.py [--github-output] [--deploy] [--tests]
# Compares the checked-out commit with its first parent (a pull request's merge commit, or the merge commit that landed on main) and prints
# docs_only=true when every changed file is docs: docs/**, **/NOTES.md or **/README.md. Everything else is code, data/*.json and apps/**
# included, because those flip production switches. Any doubt prints docs_only=false, so the full checks run. A head that is not a merge
# commit (a rebase, or a direct push of several commits) is a doubt: its first-parent diff is only the last commit.
# --github-output  also writes the result to $GITHUB_OUTPUT.
# --deploy         for deploy.yml: also prints deploy=false only when the change is docs-only AND the deploy run before this one succeeded.
#                  GitHub keeps one pending run per concurrency group, so a docs-only merge cancels the pending run of the code merge
#                  before it; skipping then would leave that code undeployed. Needs GH_TOKEN, GITHUB_REPOSITORY and GITHUB_RUN_ID.
# --tests          prints the test files that read a docs file: guards.yml runs them when the change is docs-only.

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC_NAMES = ("NOTES.md", "README.md")
# Every test that reads a docs file. apps/core/tests/test_docs_only.py fails when a test that does is missing here.
DOCS_TESTS = (
    "apps/core/tests/test_analytics.py",
    "apps/measures/tests/test_access.py",
    "apps/orgs/tests/test_registry_public_lists.py",
)
DOUBT = (OSError, subprocess.SubprocessError, ValueError, KeyError)


def is_doc(path):
    return path.startswith("docs/") or path.rsplit("/", 1)[-1] in DOC_NAMES


def docs_only(files):
    """True when there is a change and every file in it is docs; an empty change is not docs-only."""
    return bool(files) and all(is_doc(path) for path in files)


def changed_files(cwd=ROOT, base="HEAD^1", head="HEAD"):
    """Every path the head commit changes against the base. A rename counts as a delete and an add, so a file moved out of docs/ is code."""
    out = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", "-z", base, head],
        cwd=cwd,
        capture_output=True,
        check=True,
        timeout=60,
    ).stdout
    return [path for path in out.decode("utf-8", "surrogateescape").split("\0") if path]


def is_merge(cwd=ROOT, head="HEAD"):
    """True for a merge commit: only its first-parent diff is the whole change, which a rebase or a push of several commits is not."""
    out = subprocess.run(
        ["git", "rev-list", "--parents", "-n", "1", head],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    ).stdout
    return len(out.split()) > 2


def previous_deploy_succeeded(runs, run_id):
    """True when the newest finished deploy run before this one ended in success (runs: the API's workflow_runs)."""
    earlier = sorted((r for r in runs if r["id"] < run_id), key=lambda r: r["id"], reverse=True)
    return bool(earlier) and earlier[0]["conclusion"] == "success"


def finished_deploy_runs():
    out = subprocess.run(
        [
            "gh",
            "api",
            "-X",
            "GET",
            "repos/%s/actions/workflows/deploy.yml/runs" % os.environ["GITHUB_REPOSITORY"],
            "-f",
            "branch=main",
            "-f",
            "status=completed",
            "-f",
            "per_page=20",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    ).stdout
    return json.loads(out)["workflow_runs"]


def emit(name, value, to_output):
    line = "%s=%s" % (name, "true" if value else "false")
    print(line)
    if to_output and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
            handle.write(line + "\n")


def main(argv):
    if "--tests" in argv:
        print(" ".join(DOCS_TESTS))
        return 0
    to_output = "--github-output" in argv
    try:
        files = changed_files()
        merge = is_merge()
    except DOUBT as exc:
        print("::warning::Could not read the change (%s); running every check." % exc)
        files, merge = [], False
    only = docs_only(files) and merge
    code = [path for path in files if not is_doc(path)]
    if files and not merge:
        print(
            "::notice::The head is not a merge commit, so its first-parent diff may miss earlier commits of the push; running every check."
        )
    elif only:
        print("::notice::Docs-only change (%d files)." % len(files))
    elif code:
        more = " and %d more" % (len(code) - 5) if len(code) > 5 else ""
        print("::notice::Code in this change: %s%s" % (", ".join(code[:5]), more))
    emit("docs_only", only, to_output)
    if "--deploy" in argv:
        skip = only
        if only:
            try:
                runs = finished_deploy_runs()
                skip = previous_deploy_succeeded(runs, int(os.environ["GITHUB_RUN_ID"]))
            except DOUBT as exc:
                print("::warning::Could not read the deploy before this one (%s); deploying." % exc)
                skip = False
            if not skip:
                print(
                    "::notice::The deploy before this one did not succeed, so this run deploys the head."
                )
        emit("deploy", not skip, to_output)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
