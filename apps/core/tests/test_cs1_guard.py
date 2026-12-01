"""CS1 guard (docs/MASTER-PLAN.md 6.1): with BV_COUNTRY set, no page, list, sitemap entry, search result or message of the other country is reachable. One probe per model that carries a country; a new such model fails `test_every_country_model_has_a_probe` until it gets one. Style of apps/orgs/tests/test_m1_separation.py."""

from dataclasses import replace
from datetime import date

import pytest
from django.apps import apps
from django.test import Client
from django.urls import reverse

from apps.core import launch
from apps.events.tests.conftest import english, stranger  # noqa: F401
from apps.jobs import config as jobs_config
from apps.messaging import config as messaging_config
from apps.nearme import config as nearme_config
from apps.orgs.tests.conftest import il_registry, us_registry  # noqa: F401

from . import cs1_probes_more as more
from .test_cs1_world import COUNTRIES, NUMBER, build

pytestmark = pytest.mark.django_db
PAIRS = (("US", "IL"), ("IL", "US"))  # (this deploy's country, the other)


@pytest.fixture
def world(us_registry, il_registry, monkeypatch):  # noqa: F811
    real = launch.numbers()
    monkeypatch.setattr(launch, "numbers", lambda: replace(real, explore_min_days=0))
    monkeypatch.setattr(jobs_config, "enabled", lambda: True)
    real_messaging = messaging_config.settings()
    monkeypatch.setattr(messaging_config, "settings", lambda: replace(real_messaging, enabled=True))
    monkeypatch.setattr(nearme_config, "settings", lambda: nearme_config.Settings(enabled=True))
    return {code: build(code) for code in COUNTRIES}


def asked(settings, code, user=None):
    settings.BV_COUNTRY = code
    client = Client()
    if user is not None:
        client.force_login(user)
    return client


def body(response):
    assert response.status_code == 200
    return response.content.decode()


def sees(client, name, *args, **query):
    return client.get(reverse(name, args=args), query)


def never(client, other, *names):
    """Pages that list things: none shows the other country's marker."""
    for name in names:
        response = sees(client, name)
        assert response.status_code in (200, 302), name
        assert other.name not in response.content.decode(), name


def gone_and_open(client, mine, other, name, args_of):
    """The other country's address answers 404 while the same address for this country opens (so a pass is not an empty page)."""
    assert sees(client, name, *args_of(other)).status_code == 404, name
    assert sees(client, name, *args_of(mine)).status_code == 200, name


def p_organization(settings, mine, other):
    client = asked(settings, mine.code)
    gone_and_open(client, mine, other, "orgs:page", lambda s: (s.org.slug,))
    sitemap = body(client.get("/sitemap.xml"))
    assert mine.org.slug in sitemap and other.org.slug not in sitemap
    never(client, other, "pages:home", "orgs:find", "events:list", "nearme:find")


def p_event(settings, mine, other):
    client = asked(settings, mine.code)
    gone_and_open(client, mine, other, "events:detail", lambda s: (s.day.pk,))
    assert sees(client, "events:ics", other.day.pk).status_code == 404
    assert f"/opportunities/{other.day.pk}/" not in body(client.get("/sitemap.xml"))
    assert other.name not in body(sees(client, "events:list", q="Day"))


def p_job(settings, mine, other):
    client = asked(settings, mine.code)
    gone_and_open(client, mine, other, "jobs:detail", lambda s: (s.job.pk,))
    assert other.name not in body(sees(client, "jobs:list"))
    assert f"/jobs/{other.job.pk}/" not in body(client.get("/sitemap.xml"))


def p_user(settings, mine, other):
    client = asked(settings, mine.code)
    gone_and_open(client, mine, other, "profiles:detail", lambda s: (s.handle,))
    assert sees(client, "messaging:compose", other.handle).status_code == 404


def p_message(settings, mine, other):
    for side in (
        mine,
        other,
    ):  # the member of the other country opens only their own country's messages
        client = asked(settings, mine.code, side.user)
        assert sees(client, "messaging:detail", other.message.pk).status_code == 404
        assert f"Hello {other.name}" not in body(sees(client, "messaging:inbox"))
    client = asked(settings, mine.code, mine.user)
    assert sees(client, "messaging:detail", mine.message.pk).status_code == 200
    assert f"Hello {mine.name}" in body(sees(client, "messaging:inbox"))


def p_register(settings, mine, other):
    """The register's own pages and every row built on a register number: entries, claims, imports, removal requests, notes noted before joining, queued messages and invitations all live under an address that carries the country."""
    client = asked(settings, mine.code)
    number = NUMBER[other.code]
    for name in ("orgs:listed", "orgs:removal", "hours:self_report", "messaging:compose_nonprofit"):
        assert sees(client, name, other.code, number).status_code == 404, name
    assert sees(client, "orgs:browse", other.code).status_code == 404
    assert sees(client, "orgs:browse", mine.code).status_code == 200
    assert sees(client, "orgs:listed", mine.code, NUMBER[mine.code]).status_code in (200, 302)
    found = body(sees(client, "orgs:find", q="example"))
    assert NUMBER[other.code] not in found
    assert sees(client, "orgs:new", kind="nonprofit", country=other.code).status_code == 404


def p_sponsor(settings, mine, other):
    from apps.core import markets  # noqa: PLC0415
    from apps.sponsors import ads  # noqa: PLC0415

    client = asked(settings, mine.code)
    request = client.get("/en/").wsgi_request
    shown = ads.pick(markets.of(request), "home", (), date.today())
    assert shown is not None and shown.market == mine.code


def p_external(settings, mine, other, monkeypatch=None):
    from apps.core import markets  # noqa: PLC0415
    from apps.external import services  # noqa: PLC0415

    client = asked(settings, mine.code)
    request = client.get("/en/").wsgi_request
    assert markets.of(request) == mine.code
    assert not services.listed(markets.of(request)).filter(source__org=other.org).exists()


def p_nearme(settings, mine, other):
    """Near me is a redirect to Find; Find's Nonprofits tab lists one country only (FD1)."""
    client = asked(settings, mine.code)
    assert sees(client, "nearme:search").status_code == 301
    page = body(sees(client, "nearme:find", tab="nonprofits"))
    assert mine.name in page and other.name not in page
    typed = body(sees(client, "nearme:find", tab="nonprofits", near=other.org.city))
    assert other.name not in typed


def p_find(settings, mine, other):
    """The Find page's opportunities, every filter's counts and the saved-search links stay inside the country (FD1)."""
    client = asked(settings, mine.code)
    for query in ({}, {"cause": "food"}, {"view": "month"}, {"near": other.org.city}):
        page = body(sees(client, "nearme:find", **query))
        assert other.name not in page, query
    assert mine.name in body(sees(client, "nearme:find"))  # so the pass is not an empty page
    for name in ("nearme:find_open", "nearme:find_stop"):
        assert sees(client, name, other.search.token).status_code == 404, name
    assert sees(client, "nearme:find_open", mine.search.token).status_code == 302
    assert sees(client, "nearme:find_stop", mine.search.token).status_code == 200


def p_waitlist(settings, mine, other):
    """Sign-ups are written, never listed: no visitor page names another person's entry."""
    client = asked(settings, mine.code)
    for name in ("waitlist:join", "pages:home"):
        assert f"{other.code.lower()}.wait@example.com" not in sees(client, name).content.decode()


def p_giving(settings, mine, other):
    """A business's pledges show on its own page and its manage pages; the other country's address answers 404, so its pledge words never reach this instance (BZ4)."""
    from unittest import mock  # noqa: PLC0415

    from apps.giving import config as giving_config  # noqa: PLC0415
    from apps.giving.models import GivingPledge  # noqa: PLC0415

    for side in (mine, other):
        side.org.kind = "business"
        side.org.save(update_fields=["kind"])
        GivingPledge.objects.create(
            organization=side.org, country=side.code, kind="item", title=f"Pledge {side.name}",
            terms="Made-up terms.", units=3, state="approved",
        )  # fmt: skip
    with mock.patch.object(giving_config, "enabled", lambda: True):
        client = asked(settings, mine.code, mine.user)
        page = body(client.get(f"/en/o/{mine.org.slug}/"))
        assert f"Pledge {mine.name}" in page and f"Pledge {other.name}" not in page
        assert sees(client, "orgs:page", other.org.slug).status_code == 404
        assert sees(client, "giving:manage", other.org.slug).status_code == 404
        assert sees(client, "giving:manage", mine.org.slug).status_code == 200


def p_donation(settings, mine, other):
    """A donation record is never listed on a page and is read only by its own donor: the other country's reference does not finish through this country's member (BZ8b)."""
    from django.core.exceptions import PermissionDenied  # noqa: PLC0415

    from apps.giving import donations  # noqa: PLC0415
    from apps.giving.models import Donation  # noqa: PLC0415
    from apps.sponsors.models import Payment  # noqa: PLC0415

    for side in (mine, other):
        payment = Payment.objects.create(
            kind=Payment.DONATION, user=side.user, amount=500,
            currency="USD" if side.code == "US" else "ILS",
            provider="fake", reference=f"cs1-{side.code}",
        )  # fmt: skip
        Donation.objects.create(user=side.user, country=side.code, payment=payment)
    with pytest.raises(PermissionDenied):
        donations.finish_wallet(mine.user, f"cs1-{other.code}", {})
    page = body(sees(asked(settings, mine.code, mine.user), "orgs:page", mine.org.slug))
    assert f"cs1-{other.code}" not in page


PROBES = {
    "accounts.User": p_user,
    "events.Event": p_event,
    "orgs.Organization": p_organization,
    "orgs.RegistryEntry": p_register,
    "orgs.RegistryClaim": p_register,
    "orgs.Enrichment": p_register,
    "orgs.RemovalRequest": p_register,
    "hours.SelfReportedHours": p_register,
    "sponsors.Sponsor": p_sponsor,
    "waitlist.Entry": p_waitlist,
    "external.ExternalSource": p_external,
    "messaging.Message": p_message,
    "messaging.QueuedMessage": p_register,
    "messaging.NonprofitInvite": p_register,
    "jobs.JobOpening": p_job,
    "nearme.OrgPlace": p_nearme,
    "nearme.SavedSearch": p_find,
    "giving.GivingPledge": p_giving,
    "giving.Donation": p_donation,
    "proposals.Proposal": more.p_proposal,
    "credentials.Credential": more.p_credential,
    "credentials.Recognised": more.p_recognised,
}


def country_models():
    """Every model with a column named country, market or ending in _country."""
    return {
        model._meta.label
        for model in apps.get_models()
        if any(
            getattr(f, "column", None)
            and (f.name in ("country", "market") or f.name.endswith("_country"))
            for f in model._meta.get_fields()
        )
    }


def test_every_country_model_has_a_probe():
    assert country_models() == set(PROBES), "a model with a country needs a probe in PROBES (CS1)"


@pytest.mark.parametrize(("code", "other"), PAIRS)
@pytest.mark.parametrize("label", sorted(PROBES))
def test_no_object_of_the_other_country_is_reachable(settings, world, code, other, label):
    PROBES[label](settings, world[code], world[other])
