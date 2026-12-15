#!/usr/bin/env python3
"""Decides whether deploy.yml builds and deploys this run: only when main differs from what each country serves by more than docs, and its guards passed (docs/OPS.md, How a deploy works)."""
# Usage: python3 scripts/deploy_plan.py
# Environment (deploy.yml passes it): MATRIX (the JSON that scripts/country_matrix.py prints), REGION, CHECK_CHANGED, GITHUB_SHA, GITHUB_REPOSITORY
# and GH_TOKEN; the runner sets GITHUB_OUTPUT and GITHUB_STEP_SUMMARY. Writes deploy=true or deploy=false to GITHUB_OUTPUT.
# CHECK_CHANGED is "true" for the daily run and for a manual run that asks for "only if changed". Any other value is a manual run, which always
# deploys and only reports what the guards said.
# What is serving: each country's Cloud Run service runs an image named bv-web:<commit>. That commit is compared with GITHUB_SHA, the head of main.
#   Equal: nothing to deploy. Different: git lists the files that differ, and a difference that is only docs (scripts/docs_only.py) is nothing to
#   deploy either. Any doubt deploys (a service or a commit that cannot be read, an image this workflow did not build), so the worst case is one
#   deploy too many, never a missed one.
# The guards: something to deploy needs a successful `guards` push run on the head. That run may be the cheap one that reuses the merged pull request's green run
#   for identical files (scripts/reuse_guards.py, BV-CI3); the gate itself reads only the push run's conclusion and is unchanged. Still running: no deploy this time, the next run takes it.
#   Failed, missing or unreadable: no deploy, and the run ends red so that someone looks.

import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docs_only  # noqa: E402  (one definition of what counts as docs, shared with guards.yml)

SHA = re.compile(r"[0-9a-f]{40}")
DOUBT = (OSError, subprocess.SubprocessError, ValueError, KeyError)


def capture(cmd, timeout):
    """Standard output of a command. A failure raises OSError carrying the command's own last line of error text."""
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if done.returncode:
        words = done.stderr.strip().splitlines() or ["exit status %d" % done.returncode]
        raise OSError(words[-1][:200])
    return done.stdout


def commit_of(image):
    """The commit in a release image name (<registry>/<project>/<repository>/bv-web:<commit>); None for anything else: the placeholder image, a digest, an empty name."""
    name, _, tag = image.strip().rpartition(":")
    return tag if name and "@" not in name and SHA.fullmatch(tag) else None


def serving_image(service, region):
    """The image a Cloud Run service runs now: the same read the deploy job makes before it backs up (deploy.yml, Find the release that is serving now)."""
    command = ["gcloud", "run", "services", "describe", service, "--region", region]
    return capture(
        [*command, "--format=value(spec.template.spec.containers[0].image)"], 120
    ).strip()


def files_between(base, head):
    return docs_only.changed_files(base=base, head=head)


def reason(exc):
    """A short reason for a failure: the exit status of a failed git, or the error's own words."""
    if isinstance(exc, subprocess.CalledProcessError):
        program = exc.cmd if isinstance(exc.cmd, str) else exc.cmd[0]
        return "%s exit status %d" % (program, exc.returncode)
    return str(exc)


def judge(service, image, head):
    """(needs a deploy, one line that says why) for one country's service."""
    base = commit_of(image)
    if not image:
        return True, "%s: the release it serves could not be read." % service
    if base is None:
        return True, "%s: serves %s, which this workflow did not build." % (service, image)
    if base == head:
        return False, "%s: already serves %s, the head of main." % (service, head[:7])
    try:
        files = files_between(base, head)
    except DOUBT as exc:
        return True, "%s: serves %s; the difference to %s could not be read (%s)." % (
            service,
            base[:7],
            head[:7],
            reason(exc),
        )
    code = [path for path in files if not docs_only.is_doc(path)]
    where = "%s: serves %s; main (%s)" % (service, base[:7], head[:7])
    if not files:
        return False, "%s has the same files." % where
    if not code:
        return False, "%s differs in %d docs files only." % (where, len(files))
    more = " and %d more" % (len(code) - 5) if len(code) > 5 else ""
    return True, "%s differs in %d files outside docs: %s%s." % (
        where,
        len(code),
        ", ".join(code[:5]),
        more,
    )


def guards_runs(head):
    out = capture(
        [
            "gh",
            "api",
            "-X",
            "GET",
            "repos/%s/actions/workflows/guards.yml/runs" % os.environ["GITHUB_REPOSITORY"],
            "-f",
            "head_sha=" + head,
            "-f",
            "event=push",
            "-f",
            "per_page=10",
        ],
        60,
    )
    return json.loads(out)["workflow_runs"]


def guards_state(runs):
    """'success', 'running', 'failed' or 'missing' from the guards push runs of one commit (the API's workflow_runs; the newest counts)."""
    if not runs:
        return "missing"
    run = max(runs, key=lambda item: item["id"])
    if run["status"] != "completed":
        return "running"
    return "success" if run["conclusion"] == "success" else "failed"


def finish(deploy, lines, verdict, code=0):
    """Print the reasons and the verdict, write deploy=... for the jobs that follow and a short summary for the run page."""
    for line in [*lines, verdict]:
        print(line)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
            handle.write("deploy=%s\n" % ("true" if deploy else "false"))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
            handle.write(
                "### Deploy check\n%s\n**%s**\n" % ("".join("- %s\n" % t for t in lines), verdict)
            )
    return code


def main():
    head = os.environ["GITHUB_SHA"]
    check = os.environ.get("CHECK_CHANGED") == "true"
    services = [leg["service"] for leg in json.loads(os.environ["MATRIX"])["include"]]
    lines, need = [], True
    if check:
        verdicts = []
        for service in services:
            try:
                image = serving_image(service, os.environ["REGION"])
            except DOUBT as exc:
                lines.append(
                    "%s: reading the release it serves failed (%s)." % (service, reason(exc))
                )
                verdicts.append((True, ""))
                continue
            verdicts.append(judge(service, image, head))
        lines += [text for _, text in verdicts if text]
        need = any(flag for flag, _ in verdicts)
        if not need:
            return finish(False, lines, "Nothing to deploy.")
    try:
        state = guards_state(guards_runs(head))
    except DOUBT as exc:
        state = "unreadable"
        lines.append("The guards result of %s could not be read (%s)." % (head[:7], reason(exc)))
    lines.append("Guards on %s: %s." % (head[:7], state))
    if not check:
        return finish(True, lines, "Manual run: deploying %s." % head[:7])
    if state == "success":
        return finish(True, lines, "Deploying %s." % head[:7])
    if state == "running":
        print("::warning::The guards are still running on %s; this run deploys nothing." % head[:7])
        return finish(
            False, lines, "Not deployed: the guards have not finished. The next run takes it."
        )
    print("::error::The guards did not pass on %s (%s); nothing was deployed." % (head[:7], state))
    return finish(False, lines, "Not deployed: the guards did not pass.", code=1)


if __name__ == "__main__":
    sys.exit(main())
