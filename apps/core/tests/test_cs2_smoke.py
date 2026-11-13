"""scripts/smoke.py with an instance's own host and country (slice CS2): the same checks as before without the two options, and with them a run.app address must lead to that host, the canonical link must name it and the other country's form must be refused."""

import importlib.util

import pytest

from apps.accounts.tests.client_address import ROOT

spec = importlib.util.spec_from_file_location("smoke_cs2", ROOT / "scripts" / "smoke.py")
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)

RUN_APP = "https://bv-web-il-1.europe-west1.run.app"
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
    "Permissions-Policy": "geolocation=(self)",
    "X-Frame-Options": "DENY",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
}


def site(host, serves, canonical_host=None):
    """A fake instance: `serves` is the country it answers for ('' for today's two-market site)."""
    canonical_host = canonical_host or host
    home = (
        f'<html><link rel="canonical" href="https://{canonical_host}/en/">'
        '<link href="/static/a.0123456789ab.css" rel="stylesheet">Better Volunteer'
    )

    def fetch(base, path, forwarded):
        if base.endswith(".run.app") and path != "/health":
            return 301, {"Location": f"https://{host}{path}"}, ""
        if path == "/health":
            return 200, {}, "ok"
        if path.startswith("/en/?country="):
            asked = path.rsplit("=", 1)[1]
            return (404 if serves and asked != serves else 200), HEADERS, home
        if path == "/en/":
            return 200, HEADERS, home
        if path == "/he/":
            return 200, {}, '<html dir="rtl">עדיף להתנדב'
        return 200, {"Content-Type": "text/css"}, ""

    return fetch


def run(monkeypatch, fetch, base, **options):
    monkeypatch.setattr(smoke, "fetch", fetch)
    return smoke.run_checks(base, False, **options)


def test_without_the_options_a_run_app_address_has_the_same_nine_checks_as_before(monkeypatch):
    results = run(monkeypatch, site("bettervolunteer.org", ""), RUN_APP)
    assert len(results) == 9 and all(ok for _, ok, _ in results)
    results = run(monkeypatch, site("bettervolunteer.org", ""), "https://bettervolunteer.org")
    assert len(results) == 8 and all(ok for _, ok, _ in results)


def test_an_israeli_instance_passes_with_its_host_and_country(monkeypatch):
    fetch = site("il.bettervolunteer.org", "IL")
    results = run(monkeypatch, fetch, RUN_APP, host="il.bettervolunteer.org", country="IL")
    assert all(ok for _, ok, _ in results), results
    assert [name for name, _, _ in results][-2:] == [
        "canonical link names the host",
        "serves only IL",
    ]


def test_a_run_app_address_that_leads_to_the_other_countrys_host_fails(monkeypatch):
    results = run(
        monkeypatch,
        site("bettervolunteer.org", "IL"),
        RUN_APP,
        host="il.bettervolunteer.org",
        country="IL",
    )
    failed = {name for name, ok, _ in results if not ok}
    assert "run.app redirects to the main address" in failed


def test_a_canonical_link_naming_the_wrong_host_fails(monkeypatch):
    fetch = site("il.bettervolunteer.org", "IL", canonical_host="bettervolunteer.org")
    results = run(
        monkeypatch,
        fetch,
        "https://il.bettervolunteer.org",
        host="il.bettervolunteer.org",
        country="IL",
    )
    assert {name for name, ok, _ in results if not ok} == {"canonical link names the host"}


@pytest.mark.parametrize("serves", ["", "US"])
def test_a_deploy_that_does_not_refuse_the_other_country_fails_the_country_check(
    monkeypatch, serves
):
    results = run(
        monkeypatch,
        site("il.bettervolunteer.org", serves),
        "https://il.bettervolunteer.org",
        country="IL",
    )
    failed = {name for name, ok, _ in results if not ok}
    assert failed == {"serves only IL"}


def test_the_command_line_takes_the_two_options(monkeypatch, capsys):
    seen = {}
    monkeypatch.setattr(smoke, "wait_until_ready", lambda *args: True)
    monkeypatch.setattr(
        smoke,
        "run_checks",
        lambda base, forwarded, host, country: (
            seen.update(base=base, host=host, country=country) or []
        ),
    )
    assert (
        smoke.main(["smoke.py", RUN_APP, "--host", "il.bettervolunteer.org", "--country", "IL"])
        == 0
    )
    assert seen == {"base": RUN_APP, "host": "il.bettervolunteer.org", "country": "IL"}
    assert (
        smoke.main(["smoke.py", RUN_APP]) == 0 and seen["host"] is None and seen["country"] is None
    )
    assert smoke.main(["smoke.py", RUN_APP, "--country", "FR"]) == 2
