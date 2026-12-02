"""The shared password of the online test website (SB1b): every path but /health answers 401 without it (the tools, static files, the admin, robots.txt, a Switch person link), a wrong or malformed answer is a 401 and never a 500, the right one opens the page, plain http is sent to https first, and a site with debug off and no password is shut."""

import base64

import pytest

from apps.sandbox import gate, signing

pytestmark = pytest.mark.django_db

PASSWORD = "probe-" + "p" * 24  # made up for the test; the real one lives only in Secret Manager


def basic(name, password):
    return "Basic " + base64.b64encode(f"{name}:{password}".encode()).decode()


@pytest.fixture
def gated(sandbox, settings):
    settings.SANDBOX_PASSWORD = PASSWORD
    settings.MIDDLEWARE = ["apps.sandbox.gate.SharedPasswordMiddleware", *settings.MIDDLEWARE]


CLOSED = [
    "/",
    "/en/",
    "/sandbox/",
    "/sandbox/outbox/",
    "/sandbox/reset/",
    "/static/sandbox/banner.css",
    "/static/css/tokens.css",
    "/en/admin/",
    "/robots.txt",
    "/health/",
    "/en/login/",
]


@pytest.mark.parametrize("path", CLOSED)
def test_every_path_asks_for_the_password(gated, web, path):
    response = web.get(path)
    assert response.status_code == 401
    assert response["WWW-Authenticate"].startswith('Basic realm="Better Volunteer test site"')
    assert response["X-Robots-Tag"] == "noindex, nofollow"
    assert response["Cache-Control"] == "no-store"


def test_a_switch_person_link_asks_for_the_password_before_it_signs_anyone_in(gated, web):
    response = web.get(f"/sandbox/link/{signing.token('staff')}/")
    assert response.status_code == 401
    assert "_auth_user_id" not in web.session


def test_a_post_asks_for_the_password_too(gated, web):
    assert web.post("/sandbox/in/", {"person": "staff"}).status_code == 401
    assert "_auth_user_id" not in web.session


def test_health_stays_open_and_says_only_ok(gated, web):
    response = web.get("/health")
    assert response.status_code == 200
    assert response.content == b"ok"


@pytest.mark.parametrize(
    "header",
    [
        basic("test", "wrong-password"),
        basic("test", PASSWORD + "x"),
        basic("test", PASSWORD[:-1]),
        basic("test", ""),
        "Basic !!!not-base64!!!",
        "Basic " + base64.b64encode(b"no colon here").decode(),
        "Basic " + base64.b64encode(b"test:\xff\xfe\xfd").decode(),
        "Basic ",
        "Basic",
        "Bearer " + PASSWORD,
        PASSWORD,
    ],
)
def test_a_wrong_or_broken_answer_is_401_never_500(gated, web, header):
    assert web.get("/en/", HTTP_AUTHORIZATION=header).status_code == 401


@pytest.mark.parametrize("name", ["test", "", "anything at all"])
def test_the_right_password_opens_the_page_whatever_the_name(gated, web, name):
    response = web.get("/en/", HTTP_AUTHORIZATION=basic(name, PASSWORD))
    assert response.status_code == 200
    assert b"sandbox-banner" in response.content


def test_the_right_password_opens_the_tools_and_a_switch_link(seeded, gated, web):
    auth = {"HTTP_AUTHORIZATION": basic("test", PASSWORD)}
    assert web.get("/sandbox/", **auth).status_code == 200
    page = web.get(f"/sandbox/link/{signing.token('seasoned')}/", follow=True, **auth)
    assert page.status_code == 200
    assert page.context["user"].is_authenticated


def test_plain_http_goes_to_https_before_the_password_is_asked(gated, web, settings):
    settings.SECURE_SSL_REDIRECT = True
    response = web.get("/en/?x=1")
    assert response.status_code == 301
    assert response["Location"] == "https://sandbox.test/en/?x=1"


def test_without_a_password_a_site_with_debug_off_is_shut(gated, web, settings):
    settings.SANDBOX_PASSWORD = ""
    settings.DEBUG = False
    assert web.get("/en/").status_code == 503
    assert web.get("/health").status_code == 200


def test_without_a_password_the_local_sandbox_stays_open(gated, web, settings):
    settings.SANDBOX_PASSWORD = ""
    settings.DEBUG = True
    assert web.get("/en/").status_code == 200


def test_the_comparison_is_constant_time_on_hashes():
    # The same function is used whatever the guess: hmac.compare_digest on two SHA-256 digests of equal length.
    assert gate.password_ok(basic("a", PASSWORD), PASSWORD) is True
    assert gate.password_ok(basic("a", PASSWORD.upper()), PASSWORD) is False
    assert len(gate._digest(b"short")) == len(
        gate._digest(b"a much longer guess than the password")
    )
