"""Pages: the switch, the market, filters, expiry, the apply link, the nonprofit's page, reports, staff hide and the sitemap."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.core import sitemap
from apps.jobs.models import JobOpening, JobReport

from .conftest import make_job, make_org

pytestmark = pytest.mark.django_db
LIST = "jobs:list"


def get(client, market, name, *args, **query):
    client.cookies["bv_market"] = market
    return client.get(reverse(name, args=args), query)


def test_every_page_is_404_while_off(off, org, users, client):
    job = make_job(org)
    client.force_login(users["owner"])
    for name, args in (
        (LIST, ()),
        ("jobs:detail", (job.pk,)),
        ("jobs:report", (job.pk,)),
        ("jobs:manage", ()),
    ):
        url = (
            reverse(name, args=args)
            if name != "jobs:manage"
            else reverse(name, kwargs={"org": org.slug})
        )
        assert client.get(url).status_code == 404, name


def test_the_shipped_file_is_on():
    """On since J2 (the owner's decision of 2026-11-14, docs/PLAN.md items 80 to 84); turning it off is a pull request that changes this test."""
    from apps.jobs import config  # noqa: PLC0415

    config.settings.cache_clear()
    assert config.enabled() is True


def test_the_list_shows_one_country_only(on, org, users, client):
    il = make_org(users["stranger"], "Tel Aviv Kitchen", "Tel Aviv", country="IL")
    make_job(org, "American job")
    make_job(il, "Israeli job")
    us_page = get(client, "US", LIST).content.decode()
    il_page = get(client, "IL", LIST).content.decode()
    assert "American job" in us_page and "Israeli job" not in us_page
    assert "Israeli job" in il_page and "American job" not in il_page


def test_a_direct_link_to_the_other_countrys_job_still_opens(on, users, client):
    il = make_org(users["stranger"], "Tel Aviv Kitchen", "Tel Aviv", country="IL")
    job = make_job(il, "Israeli job")
    assert get(client, "US", "jobs:detail", job.pk).status_code == 200


def test_expired_closed_hidden_and_unapproved_are_not_listed(on, org, users, client):
    make_job(org, "Live")
    make_job(org, "Old", expires_on=timezone.localdate() - timedelta(days=1))
    make_job(org, "Closed", status="closed")
    make_job(org, "Hidden", status="hidden")
    pending = make_org(users["stranger"], "Pending", "Austin", status="pending")
    make_job(pending, "Unapproved")
    page = get(client, "US", LIST).content.decode()
    assert "Live" in page
    for gone in ("Old", "Closed", "Hidden", "Unapproved"):
        assert f">{gone}<" not in page


def test_the_team_sees_its_expired_job_and_strangers_get_404(on, org, users, client):
    job = make_job(org, expires_on=timezone.localdate() - timedelta(days=1))
    assert client.get(job.get_absolute_url()).status_code == 404
    client.force_login(users["owner"])
    assert client.get(job.get_absolute_url()).status_code == 200


def test_filters_by_cause_type_and_remote(on, org, client):
    make_job(org, "Food one", cause="food", kind="full_time")
    make_job(org, "Intern one", kind="internship", remote=True)
    assert "Food one" not in get(client, "US", LIST, kind="internship").content.decode()
    assert "Intern one" not in get(client, "US", LIST, cause="food").content.decode()
    remote = get(client, "US", LIST, remote="on").content.decode()
    assert "Intern one" in remote and "Food one" not in remote
    assert get(client, "US", LIST, kind="nonsense").status_code == 200  # a bad value is ignored


def test_place_filter_keeps_near_and_remote_and_drops_far(on, users, client):
    austin = make_org(users["owner"], "Austin Pantry", "Austin")
    dallas = make_org(users["stranger"], "Dallas Friends", "Dallas")
    make_job(austin, "Near job")
    make_job(dallas, "Far job")
    make_job(dallas, "Far remote job", remote=True)
    for job in JobOpening.objects.all():  # make_job skips the point
        from apps.nearme import places  # noqa: PLC0415

        found = places.locate("US", job.city)
        job.latitude, job.longitude = found.latitude, found.longitude
        job.save()
    page = get(client, "US", LIST, place="San Marcos, TX", radius="50").content.decode()
    assert "Near job" in page and "Far remote job" in page and ">Far job<" not in page
    assert page.index("Near job") < page.index("Far remote job")


def test_the_apply_link_opens_in_a_new_tab_without_opener(on, org, client):
    job = make_job(org)
    html = client.get(job.get_absolute_url()).content.decode()
    assert (
        'href="https://pantry.example.org/jobs/1" target="_blank" rel="noopener noreferrer"' in html
    )


def test_the_nonprofits_page_lists_its_open_jobs(on, org, client):
    make_job(org, "Kitchen lead")
    make_job(org, "Closed role", status="closed")
    html = client.get(org.get_absolute_url()).content.decode()
    assert "Kitchen lead" in html and "Closed role" not in html


def test_the_nonprofits_page_has_no_jobs_while_off(off, org, client):
    make_job(org, "Kitchen lead")
    assert "Kitchen lead" not in client.get(org.get_absolute_url()).content.decode()


def test_a_member_reports_and_a_visitor_signs_in_first(on, org, users, client):
    job = make_job(org)
    url = reverse("jobs:report", args=[job.pk])
    assert client.get(url).status_code == 302
    client.force_login(users["stranger"])
    assert client.get(url).status_code == 200
    assert client.post(url, {"reason": "scam"}).status_code == 302
    assert JobReport.objects.filter(job=job, reporter=users["stranger"]).count() == 1


def test_staff_hide_removes_a_job_from_public_pages(on, org, django_user_model, client):
    job = make_job(org)
    staff = django_user_model.objects.create_superuser("root@example.com", password=None)
    client.force_login(staff)
    reply = client.post(
        reverse("admin:jobs_jobopening_changelist"),
        {"action": "hide", "_selected_action": [job.pk]},
        follow=True,
    )
    assert reply.status_code == 200
    job.refresh_from_db()
    assert job.status == "hidden"
    client.logout()
    assert client.get(job.get_absolute_url()).status_code == 404


def test_the_sitemap_lists_jobs_only_when_on(off, org, monkeypatch):
    job = make_job(org)
    names = [name for name, _kw in sitemap.pages()]
    assert "jobs:list" not in names and "jobs:detail" not in names
    from apps.jobs import config  # noqa: PLC0415

    shipped = replace(config.settings(), enabled=True)
    monkeypatch.setattr(config, "settings", lambda: shipped)
    found = list(sitemap.pages())
    assert ("jobs:list", None) in found and ("jobs:detail", {"pk": job.pk}) in found


def test_the_export_holds_the_members_own_reports(on, org, users, client):
    job = make_job(org)
    client.force_login(users["stranger"])
    client.post(reverse("jobs:report", args=[job.pk]), {"reason": "spam"})
    data = client.get("/en/settings/export/").json()
    assert data["jobs"]["reports_made"][0]["reason"] == "spam"
