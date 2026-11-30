"""Smoke before traffic (SR3): the deploy tests each new revision at its tagged address before any traffic moves. A tagged address answers for itself (no redirect to the main address) only where ALLOWED_HOSTS names it, smoke.py tests it as it is, scripts/tagged_revision.py reads the tag and proves the traffic move, and deploy.yml runs the steps in that order and always removes the tag."""

import importlib.util
import io
import json

import pytest

from apps.accounts.tests.client_address import ROOT


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


smoke = load("smoke_sr3", "smoke.py")
tagged_revision = load("tagged_revision_sr3", "tagged_revision.py")

MAIN = "bettervolunteer.org"
TAGGED = [
    "smoke-abc1234---bv-web-abcdefghij-ew.a.run.app",
    "smoke-abc1234---bv-web-123456789012.europe-west1.run.app",
]
SERVING = "bv-web-abcdefghij-ew.a.run.app"


@pytest.fixture(autouse=True)
def hosts(settings):
    settings.WEBAUTHN_RP_ID = MAIN
    settings.ALLOWED_HOSTS = ["testserver", MAIN, SERVING, TAGGED[0], TAGGED[1]]


@pytest.mark.parametrize("host", TAGGED)
def test_a_tagged_revision_address_answers_its_own_pages(client, host):
    for path in ("/en/", "/he/", "/health"):
        assert client.get(path, HTTP_HOST=host).status_code == 200


def test_the_address_that_serves_is_still_redirected(client):
    response = client.get("/en/", HTTP_HOST=SERVING)
    assert response.status_code == 301 and response["Location"] == f"https://{MAIN}/en/"


def test_a_tagged_address_the_deploy_did_not_name_is_refused(client):
    # The pass-through is not a way in: Django's own host check still applies.
    assert client.get("/en/", HTTP_HOST="evil---bv-web-abcdefghij-ew.a.run.app").status_code == 400


def test_only_the_first_label_decides_what_is_tagged(client):
    # A dashes mark further along the name (for example in the region) is not a tag, so it is redirected like any run.app address.
    from apps.core.middleware import RunAppRedirect

    assert RunAppRedirect.is_tagged(TAGGED[0]) and RunAppRedirect.is_tagged(TAGGED[1])
    assert not RunAppRedirect.is_tagged(SERVING)
    assert not RunAppRedirect.is_tagged("bv-web-123456789012.europe-west1.run.app")
    assert not RunAppRedirect.is_tagged("bv-web-1.some---thing.run.app")


class Recorder:
    def __init__(self):
        self.results = []

    def __call__(self, name, ok, measured):
        self.results.append((name, ok))


def test_the_smoke_test_knows_a_tagged_address():
    assert smoke.is_tagged(TAGGED[0]) and smoke.is_tagged(TAGGED[1])
    assert not smoke.is_tagged(SERVING) and not smoke.is_tagged(MAIN)


def test_the_smoke_test_tests_a_tagged_address_as_it_is(monkeypatch):
    check = Recorder()
    monkeypatch.setattr(smoke, "fetch", lambda base, path, forwarded: (200, {}, ""))
    base = f"https://{TAGGED[0]}"
    assert smoke.follow_run_app_redirect(base, False, check) == base
    assert check.results == [("tagged revision answers its own pages", True)]


@pytest.mark.parametrize("status", [301, 400, 404, 500])
def test_the_smoke_test_fails_a_tagged_address_that_does_not_answer_its_pages(monkeypatch, status):
    check = Recorder()
    monkeypatch.setattr(smoke, "fetch", lambda base, path, forwarded: (status, {}, ""))
    base = f"https://{TAGGED[0]}"
    assert smoke.follow_run_app_redirect(base, False, check) == base
    assert check.results == [("tagged revision answers its own pages", False)]


HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
    "Permissions-Policy": "geolocation=(self)",
    "X-Frame-Options": "DENY",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
}


def test_every_page_check_runs_on_the_tagged_address_itself(monkeypatch):
    seen = []
    home = '<link rel="canonical" href="https://il.bettervolunteer.org/en/"><link href="/static/a.0123456789ab.css" rel="stylesheet">Better Volunteer'

    def fetch(base, path, forwarded):
        seen.append(base)
        if path == "/health":
            return 200, {}, "ok"
        if path.startswith("/en/?country="):
            return (404 if path.endswith("US") else 200), HEADERS, home
        if path == "/he/":
            return 200, {}, '<html dir="rtl">עדיף להתנדב'
        if path.endswith(".css"):
            return 200, {"Content-Type": "text/css"}, ""
        return 200, HEADERS, home

    monkeypatch.setattr(smoke, "fetch", fetch)
    results = smoke.run_checks(
        f"https://{TAGGED[0]}", False, host="il.bettervolunteer.org", country="IL"
    )
    assert all(ok for _, ok, _ in results), results
    assert set(seen) == {f"https://{TAGGED[0]}"}  # never the revision that serves now


def describe(entries):
    return {"status": {"traffic": entries}}


SERVICE = describe(
    [
        {"latestRevision": True, "percent": 100, "revisionName": "bv-web-00041-abc"},
        {
            "tag": "smoke-abc1234",
            "revisionName": "bv-web-00042-def",
            "url": f"https://{TAGGED[0]}",
        },
    ]
)


def test_the_tagged_address_and_revision_are_read_from_the_service():
    assert tagged_revision.tagged(SERVICE, "smoke-abc1234") == (
        f"https://{TAGGED[0]}",
        "bv-web-00042-def",
    )
    assert tagged_revision.tagged(SERVICE, "smoke-other") is None
    assert tagged_revision.tagged({}, "smoke-abc1234") is None


def test_traffic_is_proved_to_have_moved_only_when_the_new_revision_has_all_of_it():
    assert tagged_revision.share(SERVICE, "bv-web-00041-abc") == 100
    assert tagged_revision.share(SERVICE, "bv-web-00042-def") == 0
    moved = describe(
        [
            {"latestRevision": True, "percent": 100, "revisionName": "bv-web-00042-def"},
            {"tag": "smoke-abc1234", "revisionName": "bv-web-00042-def", "url": "https://x"},
        ]
    )
    assert tagged_revision.share(moved, "bv-web-00042-def") == 100
    split = describe(
        [
            {"percent": 50, "revisionName": "bv-web-00041-abc"},
            {"percent": 50, "revisionName": "bv-web-00042-def"},
        ]
    )
    assert tagged_revision.share(split, "bv-web-00042-def") == 50


@pytest.mark.parametrize(
    ("argv", "service", "code"),
    [
        (["url", "smoke-abc1234"], SERVICE, 0),
        (["url", "smoke-missing"], SERVICE, 1),
        (["serving", "bv-web-00042-def"], SERVICE, 1),
        (["serving", "bv-web-00041-abc"], SERVICE, 0),
    ],
)
def test_the_script_answers_with_its_exit_code(monkeypatch, capsys, argv, service, code):
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(service)))
    assert tagged_revision.main(["tagged_revision.py", *argv]) == code


def test_the_script_refuses_bad_input(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert tagged_revision.main(["tagged_revision.py", "url", "t"]) == 2
    assert tagged_revision.main(["tagged_revision.py", "bogus", "t"]) == 2


WORKFLOW = (ROOT / ".github" / "workflows" / "deploy.yml").read_text(encoding="utf-8")
DEPLOY = WORKFLOW.split("\n  deploy:\n", 1)[1]


def code(text):
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def step(name):
    """The text of one step of the deploy job, from its name to the next step."""
    start = DEPLOY.index(f"- name: {name}\n")
    nxt = DEPLOY.find("\n      - ", start + 1)
    return DEPLOY[start : nxt if nxt != -1 else len(DEPLOY)]


def test_the_service_is_only_ever_deployed_with_no_traffic_under_a_tag():
    deploys = [line for line in code(DEPLOY).splitlines() if 'gcloud run deploy "$SERVICE"' in line]
    assert len(deploys) == 1
    deploy = step("Deploy the service with no traffic")
    assert '--no-traffic --tag "$TAG"' in deploy
    assert 'TAG="smoke-${COMMIT:0:7}"' in deploy
    # the tagged addresses are allowed hosts of that revision, in both forms Cloud Run gives
    assert "${TAG}---${SERVICE_URL#https://}" in deploy
    assert "${TAG}---${SERVICE}-${PROJECT_NUMBER}.${REGION}.run.app" in deploy
    assert "DJANGO_ALLOWED_HOSTS=${HOSTS},${TAG_HOSTS}" in deploy


def test_smoke_runs_on_the_tagged_address_before_traffic_moves():
    names = [line.split("- name: ", 1)[1] for line in DEPLOY.splitlines() if "- name: " in line]
    order = [
        names.index(n)
        for n in (
            "Deploy the service with no traffic",
            "Smoke test the new revision before it takes traffic",
            "Move all traffic to the new revision",
            "Remove the tag",
            "Create or update the daily jobs",
            "Smoke test the live service",
        )
    ]
    assert order == sorted(order)
    smoke_step = step("Smoke test the new revision before it takes traffic")
    assert 'python3 scripts/smoke.py "$TAG_URL" $SMOKE_ARGS' in smoke_step
    assert "if:" not in smoke_step  # a failure stops every later step, so traffic never moves


def test_traffic_moves_only_after_the_test_and_is_proved():
    move = step("Move all traffic to the new revision")
    assert "update-traffic" in move and "--to-latest" in move
    assert 'scripts/tagged_revision.py serving "$NEW_REVISION"' in move
    assert "update-traffic" not in code(DEPLOY.split("- name: Move all traffic", 1)[0])


def test_the_tag_is_always_removed_and_never_left_public():
    remove = step("Remove the tag")
    assert "if: always() && env.TAG_MADE == '1'" in remove
    assert '--remove-tags "$SMOKE_TAG"' in remove
    # marked before the deploy command runs, so a half-made tag is still cleaned up
    deploy = step("Deploy the service with no traffic")
    assert deploy.index("TAG_MADE=1") < deploy.index("gcloud run deploy")


def test_the_daily_jobs_wait_for_a_revision_that_passed():
    jobs = DEPLOY.index("- name: Create or update the daily jobs")
    assert jobs > DEPLOY.index("- name: Move all traffic to the new revision")


def test_the_operations_guide_describes_the_tagged_deploy_and_the_rollback():
    ops = (ROOT / "docs" / "OPS.md").read_text(encoding="utf-8")
    for phrase in ("no traffic", "tagged address", "scripts/tagged_revision.py"):
        assert phrase in ops, phrase
