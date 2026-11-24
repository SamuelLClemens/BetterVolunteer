"""The deploy plan (scripts/deploy_plan.py): what counts as serving, when a difference is only docs, how the guards gate a deploy, and that a manual run always deploys."""

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("deploy_plan", ROOT / "scripts" / "deploy_plan.py")
plan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plan)

HEAD = "a" * 40
OLD = "b" * 40
PREFIX = "europe-west1-docker.pkg.dev/proj/bv/bv-web"
DOCS = ["docs/OPS.md", "apps/jobs/NOTES.md", "README.md"]
CODE = ["apps/jobs/models.py", "data/jobs.json", ".github/workflows/deploy.yml"]


@pytest.mark.parametrize(
    ("image", "commit"),
    [
        (f"{PREFIX}:{HEAD}", HEAD),
        (f"{PREFIX}:{OLD}\n", OLD),
        ("us-docker.pkg.dev/cloudrun/container/hello", None),  # the placeholder of a first deploy
        (f"{PREFIX}@sha256:{'c' * 64}", None),  # a digest names no commit
        (f"{PREFIX}:latest", None),
        (f"{PREFIX}:{HEAD[:12]}", None),  # only a full commit counts
        (f"{PREFIX}:{HEAD.upper()}", None),
        ("", None),
    ],
)
def test_the_commit_is_read_only_from_a_release_image_name(image, commit):
    assert plan.commit_of(image) == commit


def test_a_service_that_already_serves_the_head_needs_nothing(monkeypatch):
    monkeypatch.setattr(plan, "files_between", pytest.fail)  # nothing to compare
    need, why = plan.judge("bv-x", f"{PREFIX}:{HEAD}", HEAD)
    assert not need and "already serves aaaaaaa" in why


def test_a_difference_that_is_only_docs_needs_nothing(monkeypatch):
    monkeypatch.setattr(plan, "files_between", lambda base, head: DOCS)
    need, why = plan.judge("bv-x", f"{PREFIX}:{OLD}", HEAD)
    assert not need and "3 docs files only" in why


def test_the_same_files_under_a_new_commit_need_nothing(monkeypatch):
    monkeypatch.setattr(plan, "files_between", lambda base, head: [])  # a revert, an empty merge
    need, why = plan.judge("bv-x", f"{PREFIX}:{OLD}", HEAD)
    assert not need and "same files" in why


def test_code_or_data_in_the_difference_needs_a_deploy(monkeypatch):
    monkeypatch.setattr(plan, "files_between", lambda base, head: [*DOCS, *CODE])
    need, why = plan.judge("bv-x", f"{PREFIX}:{OLD}", HEAD)
    assert need and "3 files outside docs" in why and "apps/jobs/models.py" in why


def test_the_message_names_five_files_and_counts_the_rest(monkeypatch):
    monkeypatch.setattr(
        plan, "files_between", lambda base, head: [f"apps/x/m{n}.py" for n in range(8)]
    )
    _, why = plan.judge("bv-x", f"{PREFIX}:{OLD}", HEAD)
    assert "m4.py" in why and "m5.py" not in why and "and 3 more" in why


def test_the_range_is_read_from_the_serving_commit_to_the_head(monkeypatch):
    seen = []
    monkeypatch.setattr(
        plan.docs_only, "changed_files", lambda base, head, **_: seen.append((base, head)) or []
    )
    plan.files_between(OLD, HEAD)
    assert seen == [(OLD, HEAD)]


@pytest.mark.parametrize(
    "image", ["", "us-docker.pkg.dev/cloudrun/container/hello", f"{PREFIX}:latest"]
)
def test_an_image_that_names_no_commit_deploys(monkeypatch, image):
    monkeypatch.setattr(plan, "files_between", pytest.fail)
    assert plan.judge("bv-x", image, HEAD)[0]


def test_a_commit_this_checkout_does_not_have_deploys(monkeypatch):
    def unknown(base, head):
        raise subprocess.CalledProcessError(128, ["git", "diff", base, head])

    monkeypatch.setattr(plan, "files_between", unknown)
    need, why = plan.judge("bv-x", f"{PREFIX}:{OLD}", HEAD)
    assert need and "could not be read (git exit status 128)" in why  # not the whole command line


def run_of(number, status="completed", conclusion="success"):
    return {"id": number, "status": status, "conclusion": conclusion}


@pytest.mark.parametrize(
    ("runs", "state"),
    [
        ([], "missing"),
        ([run_of(1)], "success"),
        ([run_of(1, "in_progress", None)], "running"),
        ([run_of(1, "queued", None)], "running"),
        ([run_of(1, conclusion="failure")], "failed"),
        ([run_of(1, conclusion="cancelled")], "failed"),
        ([run_of(1, conclusion="skipped")], "failed"),
        ([run_of(1, conclusion="failure"), run_of(2)], "success"),  # the newest run counts
        ([run_of(1), run_of(2, "in_progress", None)], "running"),
    ],
)
def test_the_guards_state_follows_the_newest_run(runs, state):
    assert plan.guards_state(runs) == state


MATRIX = json.dumps(
    {"include": [{"country": "US", "service": "svc-us"}, {"country": "IL", "service": "svc-il"}]}
)


@pytest.fixture
def go(monkeypatch, tmp_path):
    """Runs main() as the workflow would: returns (exit code, the deploy output, the printed text, the summary)."""
    output, summary = tmp_path / "output", tmp_path / "summary"
    for name, value in {
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(summary),
        "GITHUB_SHA": HEAD,
        "GITHUB_REPOSITORY": "owner/repo",
        "REGION": "europe-west1",
        "MATRIX": MATRIX,
    }.items():
        monkeypatch.setenv(name, value)

    def run(check, images=None, files=(), guards=(), capsys=None):
        monkeypatch.setenv("CHECK_CHANGED", "true" if check else "false")

        def serving(service, region):
            if images is None:
                pytest.fail("a manual run must not ask Cloud Run")
            if isinstance(images[service], Exception):
                raise images[service]
            return images[service]

        def runs(head):
            if isinstance(guards, Exception):
                raise guards
            if guards is None:
                pytest.fail("the guards were asked although nothing needs a deploy")
            return list(guards)

        monkeypatch.setattr(plan, "serving_image", serving)
        monkeypatch.setattr(plan, "files_between", lambda base, head: list(files))
        monkeypatch.setattr(plan, "guards_runs", runs)
        code = plan.main()
        out = capsys.readouterr().out if capsys else ""
        text = output.read_text()
        assert text.count("deploy=") == 1  # one answer, written once
        return code, text.strip(), out, summary.read_text()

    return run


NOW = {"svc-us": f"{PREFIX}:{HEAD}", "svc-il": f"{PREFIX}:{HEAD}"}
BEHIND = {"svc-us": f"{PREFIX}:{HEAD}", "svc-il": f"{PREFIX}:{OLD}"}


def test_when_both_countries_serve_the_head_nothing_deploys_and_the_guards_are_not_asked(
    go, capsys
):
    code, output, out, summary = go(True, NOW, guards=None, capsys=capsys)
    assert (code, output) == (0, "deploy=false")
    assert "Nothing to deploy." in out and "svc-il: already serves" in summary


def test_a_change_that_is_only_docs_deploys_nothing(go, capsys):
    code, output, _, _ = go(True, BEHIND, files=DOCS, guards=None, capsys=capsys)
    assert (code, output) == (0, "deploy=false")


def test_one_country_behind_with_code_deploys_after_the_guards_passed(go, capsys):
    code, output, out, summary = go(True, BEHIND, files=CODE, guards=[run_of(7)], capsys=capsys)
    assert (code, output) == (0, "deploy=true")
    assert "Guards on aaaaaaa: success." in out and "Deploying aaaaaaa." in summary


def test_a_head_whose_guards_are_still_running_is_left_for_the_next_run(go, capsys):
    code, output, out, _ = go(
        True, BEHIND, files=CODE, guards=[run_of(7, "in_progress", None)], capsys=capsys
    )
    assert (code, output) == (0, "deploy=false")  # a timing matter, not an error
    assert "::warning::" in out and "::error::" not in out


@pytest.mark.parametrize(
    "guards",
    [[run_of(7, conclusion="failure")], [], OSError("gh: HTTP 502")],
    ids=["failed", "missing", "unreadable"],
)
def test_a_head_whose_guards_did_not_pass_is_not_deployed_and_the_run_ends_red(go, capsys, guards):
    code, output, out, _ = go(True, BEHIND, files=CODE, guards=guards, capsys=capsys)
    assert (code, output) == (1, "deploy=false")
    assert "::error::" in out


def test_a_service_that_cannot_be_read_is_a_doubt_that_deploys(go, capsys):
    images = {"svc-us": f"{PREFIX}:{HEAD}", "svc-il": OSError("gcloud: PERMISSION_DENIED")}
    code, output, out, _ = go(True, images, guards=[run_of(7)], capsys=capsys)
    assert (code, output) == (0, "deploy=true")
    assert "svc-il: reading the release it serves failed (gcloud: PERMISSION_DENIED)" in out


def test_a_manual_run_always_deploys_and_does_not_ask_cloud_run(go, capsys):
    code, output, out, _ = go(False, None, guards=[run_of(7, conclusion="failure")], capsys=capsys)
    assert (code, output) == (0, "deploy=true")
    assert "Guards on aaaaaaa: failed." in out and "Manual run: deploying aaaaaaa." in out


def test_a_manual_run_deploys_even_when_the_guards_cannot_be_read(go, capsys):
    code, output, _, _ = go(False, None, guards=OSError("gh: HTTP 502"), capsys=capsys)
    assert (code, output) == (0, "deploy=true")


def test_the_commands_report_a_failure_with_the_commands_own_words(monkeypatch):
    monkeypatch.setattr(
        plan.subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(
            a, 1, "", "WARNING: x\nERROR: PERMISSION_DENIED\n"
        ),
    )
    with pytest.raises(OSError, match="^ERROR: PERMISSION_DENIED$"):
        plan.capture(["gcloud", "run"], 5)
