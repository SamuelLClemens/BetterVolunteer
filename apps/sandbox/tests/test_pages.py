"""The sandbox pages: banner and noindex everywhere, robots.txt, Sign in as for every test person with one tap and a private link, the Outbox, the Clock and Reset."""

import re
from pathlib import Path

import pytest
from django.core import mail as django_mail
from django.core.management import call_command

from apps.sandbox import signing
from apps.sandbox.models import SandboxEmail
from apps.sandbox.named import NAMED
from apps.sandbox.people import BY_KEY, PEOPLE

pytestmark = pytest.mark.django_db


def test_every_page_has_the_banner_and_noindex(seeded, web):
    for path in ("/sandbox/", "/sandbox/outbox/", "/en/", "/en/login/"):
        response = web.get(path)
        assert response.status_code == 200, path
        html = response.content.decode()
        assert "Test site: made-up people" in html, path
        assert html.count("sandbox-banner") == 1 and "sandbox/banner.css" in html
        assert 'name="robots" content="noindex, nofollow"' in html
        assert response["X-Robots-Tag"] == "noindex, nofollow"


def test_robots_txt_disallows_everything(seeded, web):
    assert web.get("/robots.txt").content.decode() == "User-agent: *\nDisallow: /\n"


@pytest.mark.parametrize("person", PEOPLE, ids=[p.key for p in PEOPLE])
def test_one_tap_signs_in_each_test_person_and_reaches_their_home(seeded, web, person):
    response = web.post("/sandbox/in/", {"person": person.key}, follow=True)
    assert response.status_code == 200
    assert response.context["user"].email == person.email
    assert response.redirect_chain, "the tap leads to the person's home"


def test_a_private_link_signs_in_and_a_forged_one_is_404(seeded, web):
    ok = web.get(f"/sandbox/link/{signing.token('coordinator')}/", follow=True)
    assert ok.status_code == 200 and ok.context["user"].email == "coordinator@example.com"
    assert web.get("/sandbox/link/not-a-token/").status_code == 404


def test_the_page_lists_every_person_and_the_waiting_teen(seeded, web):
    html = web.get("/sandbox/").content.decode()
    assert all(p.name in html for p in PEOPLE)
    assert "Teen volunteer, 16" in html and "no slice stores an age" in html


def test_the_page_lists_the_supporting_people_the_test_lines_name(seeded, web):
    html = web.get("/sandbox/").content.decode()
    assert all(BY_KEY[key].name in html for key in NAMED)
    assert html.count("Supporting people:") == 1


@pytest.mark.parametrize("key", list(NAMED))
def test_one_tap_signs_in_each_supporting_person(seeded, web, key):
    response = web.post("/sandbox/in/", {"person": key}, follow=True)
    assert response.status_code == 200
    assert response.context["user"].email == BY_KEY[key].email


def test_every_name_the_test_list_signs_in_as_is_on_the_page(seeded, web):
    """docs/TESTING.md says "Sign in as <Name>": each first name must be a person the page offers (Dana's own name is in Hebrew letters)."""
    text = (Path(__file__).resolve().parents[3] / "docs" / "TESTING.md").read_text()
    names = set(re.findall(r"Sign in as ([A-Z][a-z]+)", text))
    html = web.get("/sandbox/").content.decode()
    offered = {p.name.split()[0] for p in PEOPLE} | {BY_KEY[k].name.split()[0] for k in NAMED}
    offered.add("Dana")
    assert not names - offered, f"in docs/TESTING.md, not on the page: {sorted(names - offered)}"
    assert "Dana Cohen" in html


def test_no_email_leaves_the_sandbox(seeded, web, monkeypatch):
    import smtplib

    def refuse(*args, **kwargs):
        raise AssertionError("a connection to a mail server was opened")

    monkeypatch.setattr(smtplib.SMTP, "__init__", refuse)
    monkeypatch.setattr(smtplib.SMTP_SSL, "__init__", refuse)
    django_mail.send_mail("Hello", "Body text", "from@example.com", ["to@example.com"])
    web.post("/en/login/", {"email": "new.volunteer@example.com"})
    stored = list(SandboxEmail.objects.values_list("recipients", flat=True))
    assert "to@example.com" in stored
    assert any("new.volunteer@example.com" in r for r in stored), (
        "the sign-in code is in the Outbox"
    )
    page = web.get("/sandbox/outbox/").content.decode()
    assert "Hello" in page


def test_the_clock_runs_a_job_and_an_unknown_job_is_404(seeded, web):
    page = web.post("/sandbox/clock/", {"job": "remind_days"}).content.decode()
    assert "Result of remind_days" in page and "reminders" in page
    assert web.post("/sandbox/clock/", {"job": "nope"}).status_code == 404


@pytest.mark.django_db(transaction=True)
def test_reset_needs_the_word_and_rebuilds_the_world(sandbox, web):
    from django.contrib.auth import get_user_model

    call_command("seed_sandbox", verbosity=0)
    model = get_user_model()
    model.objects.filter(email="maya.park@example.com").delete()
    SandboxEmail.objects.create(sender="a", recipients="b", subject="old", body="x")
    web.post("/sandbox/reset/", {"confirm": "no"})
    assert not model.objects.filter(email="maya.park@example.com").exists()
    assert SandboxEmail.objects.exists()
    page = web.post("/sandbox/reset/", {"confirm": "Reset"}).content.decode()
    assert "rebuilt" in page
    assert model.objects.filter(email="maya.park@example.com").exists()
    assert not SandboxEmail.objects.exists()
