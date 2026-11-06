"""The run.app redirect (L4): every page on the temporary run.app address answers 301 to the same path on the main address, `/health` stays, the main address and every other host are untouched, and nothing is redirected where no main address is set. The deploy's smoke test (scripts/smoke.py) proves the redirect and tests the pages where it leads."""

import importlib.util

import pytest
from django.conf import settings as django_settings

from apps.accounts.tests.client_address import ROOT

spec = importlib.util.spec_from_file_location("smoke", ROOT / "scripts" / "smoke.py")
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)

MAIN = "bettervolunteer.org"
RUN_APP = ["bv-web-abcdefghij-ew.a.run.app", "bv-web-123456789012.europe-west1.run.app"]


@pytest.fixture(autouse=True)
def hosts(settings):
    settings.WEBAUTHN_RP_ID = MAIN
    settings.ALLOWED_HOSTS = ["testserver", MAIN, "notrun.app", *RUN_APP]


@pytest.mark.parametrize("host", RUN_APP)
def test_a_page_goes_permanently_to_the_main_address_with_its_path_and_query(client, host):
    response = client.get("/he/opportunities/?q=park&cause=food", HTTP_HOST=host)
    assert response.status_code == 301
    assert response["Location"] == f"https://{MAIN}/he/opportunities/?q=park&cause=food"
    assert response["Cache-Control"] == "max-age=3600"


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/en/",
        "/robots.txt",
        "/sitemap.xml",
        "/manifest.webmanifest",
        "/static/css/base.css",
        "/v/",
        "/images/abc/",
    ],
)
def test_everything_except_the_health_check_is_redirected(client, path):
    response = client.get(path, HTTP_HOST=RUN_APP[0])
    assert response.status_code == 301 and response["Location"] == f"https://{MAIN}{path}"


def test_a_form_sent_to_run_app_is_sent_on_as_a_page_request(client):
    response = client.post("/en/waitlist/", {"email": "x@example.com"}, HTTP_HOST=RUN_APP[0])
    assert response.status_code == 301 and response["Location"] == f"https://{MAIN}/en/waitlist/"


def test_a_port_in_the_host_does_not_hide_it(client):
    assert client.get("/en/", HTTP_HOST=RUN_APP[0] + ":443").status_code == 301


@pytest.mark.parametrize("host", RUN_APP)
def test_the_health_check_stays_on_run_app(client, host):
    for response in (client.get("/health", HTTP_HOST=host), client.head("/health", HTTP_HOST=host)):
        assert response.status_code == 200
    assert client.get("/health", HTTP_HOST=host).content == b"ok"
    assert client.get("/health?probe=1", HTTP_HOST=host).status_code == 200


def test_the_main_address_and_other_hosts_are_not_redirected(client):
    assert client.get("/en/", HTTP_HOST=MAIN).status_code == 200
    assert client.get("/en/", HTTP_HOST="testserver").status_code == 200
    assert (
        client.get("/en/", HTTP_HOST="notrun.app").status_code == 200
    )  # only a name ending in .run.app


def test_nothing_is_redirected_where_no_main_address_is_set(client, settings):
    settings.WEBAUTHN_RP_ID = None
    assert client.get("/en/", HTTP_HOST=RUN_APP[0]).status_code == 200


def test_the_redirect_comes_first_so_a_plain_http_request_makes_one_hop():
    assert django_settings.MIDDLEWARE[0] == "apps.core.middleware.RunAppRedirect"


class Recorder:
    def __init__(self):
        self.results = []

    def __call__(self, name, ok, measured):
        self.results.append((name, ok))


def answer(status, location=None):
    return lambda base, path, forwarded: (status, {"Location": location} if location else {}, "")


def test_the_smoke_test_proves_the_redirect_and_tests_the_pages_where_it_leads(monkeypatch):
    check = Recorder()
    monkeypatch.setattr(smoke, "fetch", answer(301, f"https://{MAIN}/en/"))
    assert smoke.follow_run_app_redirect(f"https://{RUN_APP[0]}", False, check) == f"https://{MAIN}"
    assert check.results == [("run.app redirects to the main address", True)]


@pytest.mark.parametrize(
    "fetched",
    [
        answer(200),
        answer(302, f"https://{MAIN}/en/"),
        answer(301, f"https://{MAIN}/"),
        answer(301, f"https://{RUN_APP[1]}/en/"),
        answer(301),
    ],
)
def test_the_smoke_test_fails_a_redirect_that_is_wrong_and_keeps_testing_the_address_given(
    monkeypatch, fetched
):
    check = Recorder()
    monkeypatch.setattr(smoke, "fetch", fetched)
    base = f"https://{RUN_APP[0]}"
    assert smoke.follow_run_app_redirect(base, False, check) == base
    assert check.results == [("run.app redirects to the main address", False)]


def test_the_smoke_test_leaves_any_other_address_alone(monkeypatch):
    check = Recorder()
    monkeypatch.setattr(smoke, "fetch", answer(301, "https://elsewhere.example/en/"))
    for base in (f"https://{MAIN}", "http://localhost:8080"):
        assert smoke.follow_run_app_redirect(base, False, check) == base
    assert check.results == []
