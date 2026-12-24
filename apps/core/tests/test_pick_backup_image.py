"""The backup image choice (scripts/pick_backup_image.py): the serving image while the registry has it, else the new one; a failed check stops the deploy."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location(
    "pick_backup_image", ROOT / "scripts" / "pick_backup_image.py"
)
pick = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pick)

PREFIX = "europe-west1-docker.pkg.dev/proj/bv/bv-web"
SERVING = f"{PREFIX}:{'a' * 40}"
NEW = f"{PREFIX}:{'b' * 40}"
DIGEST = f"{PREFIX}@sha256:{'c' * 64}"


def test_an_image_still_in_the_registry_is_used_without_a_warning():
    assert pick.pick(SERVING, NEW, exists=lambda image: True) == (SERVING, None)


@pytest.mark.parametrize("serving", [SERVING, DIGEST])
def test_a_missing_image_falls_back_to_the_new_one_with_a_warning(serving):
    image, warning = pick.pick(serving, NEW, exists=lambda image: False)
    assert image == NEW
    assert "no longer in the registry" in warning


def test_a_digest_reference_is_checked_as_given():
    seen = []
    pick.pick(DIGEST, NEW, exists=lambda image: seen.append(image) or True)
    assert seen == [DIGEST]


def test_a_check_that_fails_for_another_reason_is_not_hidden():
    def broken(image):
        raise pick.CheckFailed("denied")

    with pytest.raises(pick.CheckFailed):
        pick.pick(SERVING, NEW, exists=broken)


def run_gcloud(monkeypatch, code, stderr):
    done = subprocess.CompletedProcess([], code, stdout="", stderr=stderr)
    monkeypatch.setattr(pick.subprocess, "run", lambda *a, **k: done)


def test_the_gcloud_check_reads_not_found_as_missing(monkeypatch):
    run_gcloud(monkeypatch, 1, "ERROR: (gcloud) NOT_FOUND: Image not found")
    assert pick.gcloud_image_exists(SERVING) is False


def test_the_gcloud_check_reads_success_as_present(monkeypatch):
    run_gcloud(monkeypatch, 0, "")
    assert pick.gcloud_image_exists(SERVING) is True


@pytest.mark.parametrize(
    "stderr",
    [
        "PERMISSION_DENIED: Permission 'artifactregistry.repositories.get' denied",
        "network is unreachable",
        "",
    ],
)
def test_the_gcloud_check_fails_loudly_on_any_other_error(monkeypatch, stderr):
    run_gcloud(monkeypatch, 1, stderr)
    with pytest.raises(pick.CheckFailed):
        pick.gcloud_image_exists(SERVING)


def test_the_command_prints_the_choice_and_the_warning(monkeypatch, capsys):
    monkeypatch.setattr(pick, "gcloud_image_exists", lambda image: False)
    assert pick.main(["x", SERVING, NEW]) == 0
    out = capsys.readouterr()
    assert out.out.strip() == NEW
    assert out.err.startswith("::warning::")


def test_the_command_exits_1_when_the_check_fails(monkeypatch, capsys):
    def broken(image):
        raise pick.CheckFailed("denied")

    monkeypatch.setattr(pick, "gcloud_image_exists", broken)
    assert pick.main(["x", SERVING, NEW]) == 1
    assert capsys.readouterr().out == ""
