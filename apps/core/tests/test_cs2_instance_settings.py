"""An instance's own address and identity in production settings (slice CS2, docs/MASTER-PLAN.md 6.4): each host is trusted for forms on its own service only, cookies are host-only, both instances keep the passkey ID bettervolunteer.org, canonical and emailed links and the run.app redirect name the instance's own host, and the sender names the country."""

import json
import os
import subprocess
import sys

import pytest

from apps.accounts.tests.client_address import ROOT
from apps.core import seo
from apps.notify import limits

ASK = (
    "import json; from django.conf import settings as s; "
    "print(json.dumps({k: getattr(s, k, None) for k in "
    "['ALLOWED_HOSTS','CSRF_TRUSTED_ORIGINS','SESSION_COOKIE_DOMAIN','CSRF_COOKIE_DOMAIN','WEBAUTHN_RP_ID','SITE_HOST','BV_COUNTRY','DEFAULT_FROM_EMAIL']}))"
)
US_HOSTS = "bv-web-abc-ew.a.run.app,bv-web-1.europe-west1.run.app,bettervolunteer.org"
IL_HOSTS = "bv-web-il-abc-ew.a.run.app,bv-web-il-1.europe-west1.run.app,il.bettervolunteer.org"
IL_ENV = {
    "BV_COUNTRY": "IL",
    "BV_SITE_HOST": "il.bettervolunteer.org",
    "BV_WEBAUTHN_RP_ID": "bettervolunteer.org",
}


def production(hosts, **extra):
    """The production settings of a deploy, read in a fresh process the way the service reads them."""
    env = {
        "PATH": os.environ["PATH"],
        "DJANGO_SETTINGS_MODULE": "config.settings.prod",
        "DJANGO_SECRET_KEY": "not-a-secret-test-value",
        "DATABASE_URL": "sqlite:////tmp/cs2-settings-check.sqlite3",
        "DJANGO_ALLOWED_HOSTS": hosts,
        **extra,
    }
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-c", f"import django; django.setup(); {ASK}"],
        env=env,
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(done.stdout.splitlines()[-1])


def test_the_israeli_instance_trusts_only_its_own_hosts_for_forms():
    settings = production(IL_HOSTS, **IL_ENV)
    assert "https://il.bettervolunteer.org" in settings["CSRF_TRUSTED_ORIGINS"]
    assert "https://bettervolunteer.org" not in settings["CSRF_TRUSTED_ORIGINS"]
    assert sorted(settings["CSRF_TRUSTED_ORIGINS"]) == sorted(
        f"https://{h}" for h in IL_HOSTS.split(",")
    )


def test_the_united_states_instance_does_not_trust_the_israeli_host():
    settings = production(US_HOSTS)
    assert "https://bettervolunteer.org" in settings["CSRF_TRUSTED_ORIGINS"]
    assert "https://il.bettervolunteer.org" not in settings["CSRF_TRUSTED_ORIGINS"]


@pytest.mark.parametrize("hosts,extra", [(US_HOSTS, {}), (IL_HOSTS, IL_ENV)])
def test_cookies_are_host_only_so_a_session_never_crosses_between_countries(hosts, extra):
    settings = production(hosts, **extra)
    assert settings["SESSION_COOKIE_DOMAIN"] is None and settings["CSRF_COOKIE_DOMAIN"] is None


@pytest.mark.parametrize(
    "hosts,extra", [(US_HOSTS, {}), (IL_HOSTS, IL_ENV), (IL_HOSTS, {"BV_COUNTRY": "IL"})]
)
def test_both_instances_keep_the_passkey_id_of_the_main_address(hosts, extra):
    assert production(hosts, **extra)["WEBAUTHN_RP_ID"] == "bettervolunteer.org"


def test_the_united_states_deploy_is_unchanged_without_the_new_variables():
    settings = production(US_HOSTS)
    assert settings["SITE_HOST"] is None and settings["BV_COUNTRY"] == ""
    assert settings["DEFAULT_FROM_EMAIL"] == "Better Volunteer <noreply@bettervolunteer.org>"


def test_the_sender_names_the_country_and_keeps_the_one_sending_domain():
    il = production(IL_HOSTS, **IL_ENV)["DEFAULT_FROM_EMAIL"]
    assert il == "Better Volunteer Israel <noreply@bettervolunteer.org>"
    us = production(US_HOSTS, BV_COUNTRY="US")["DEFAULT_FROM_EMAIL"]
    assert us == "Better Volunteer US <noreply@bettervolunteer.org>"
    chosen = production(IL_HOSTS, DJANGO_DEFAULT_FROM_EMAIL="Custom <a@b.example>", **IL_ENV)
    assert chosen["DEFAULT_FROM_EMAIL"] == "Custom <a@b.example>"  # an explicit setting still wins


def test_the_site_host_is_forgiving_about_case_and_spaces_and_empty_means_unset():
    assert (
        production(IL_HOSTS, BV_SITE_HOST="  IL.BetterVolunteer.org ")["SITE_HOST"]
        == "il.bettervolunteer.org"
    )
    assert production(IL_HOSTS, BV_SITE_HOST="")["SITE_HOST"] is None


def test_canonical_links_and_emailed_links_name_the_instance_host(settings, rf):
    settings.WEBAUTHN_RP_ID = "bettervolunteer.org"
    settings.SITE_HOST = "il.bettervolunteer.org"
    request = rf.get("/en/", HTTP_HOST="il.bettervolunteer.org")
    assert seo.origin(request) == "https://il.bettervolunteer.org"
    assert limits.base_url() == "https://il.bettervolunteer.org"
    settings.SITE_HOST = None  # the United States: the passkey host, as before
    assert seo.origin(request) == "https://bettervolunteer.org"
    assert limits.base_url() == "https://bettervolunteer.org"


def test_a_run_app_address_of_the_israeli_service_redirects_to_the_israeli_host_not_the_us_one(
    client, settings
):
    settings.WEBAUTHN_RP_ID = "bettervolunteer.org"
    settings.SITE_HOST = "il.bettervolunteer.org"
    settings.ALLOWED_HOSTS = [
        "testserver",
        "il.bettervolunteer.org",
        "bv-web-il-1.europe-west1.run.app",
    ]
    response = client.get("/en/?x=1", HTTP_HOST="bv-web-il-1.europe-west1.run.app")
    assert response.status_code == 301
    assert response["Location"] == "https://il.bettervolunteer.org/en/?x=1"
    assert client.get("/health", HTTP_HOST="bv-web-il-1.europe-west1.run.app").status_code == 200
