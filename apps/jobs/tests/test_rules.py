"""Rules: who may post, edit and close, the limit, the https-only link, and that nothing about an applicant is stored."""

from dataclasses import replace
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.jobs import config, services
from apps.jobs.models import JobOpening, JobReport
from apps.orgs.services import RuleError

from .conftest import make_job, make_org

pytestmark = pytest.mark.django_db
DATA = {
    "title": "Cook",
    "summary": "Cook meals.",
    "kind": "part_time",
    "cause": "",
    "city": "Austin",
    "remote": False,
    "apply_url": "https://pantry.example.org/apply",
    "contact": "",
    "expires_on": timezone.localdate() + timedelta(days=10),
}


def test_the_team_posts_and_the_city_gets_a_point(on, org, users):
    job = services.post(org, "coordinator", users["coord"], dict(DATA))
    assert job.country == "US" and job.latitude and job.longitude


def test_a_viewer_cannot_post(on, org, users):
    with pytest.raises(RuleError):
        services.post(org, "viewer", users["viewer"], dict(DATA))


def test_an_unapproved_nonprofit_cannot_post(on, users):
    pending = make_org(users["owner"], "New Group", "Austin", status="pending")
    with pytest.raises(RuleError):
        services.post(pending, "owner", users["owner"], dict(DATA))


def test_a_business_cannot_post(on, users):
    biz = make_org(users["stranger"], "Shop", "Austin", kind="business")
    with pytest.raises(RuleError):
        services.post(biz, "owner", users["stranger"], dict(DATA))


def test_the_limit_comes_from_the_data_file(monkeypatch, org, users):
    tight = replace(config.settings(), enabled=True, max_active_per_org=2)
    monkeypatch.setattr(config, "settings", lambda: tight)
    for _n in range(2):
        services.post(org, "owner", users["owner"], dict(DATA))
    with pytest.raises(RuleError):
        services.post(org, "owner", users["owner"], dict(DATA))
    services.close(JobOpening.objects.first(), "owner")
    services.post(org, "owner", users["owner"], dict(DATA))  # a closed one frees a place


def test_an_end_date_beyond_the_maximum_is_refused(on, org, users):
    data = {**DATA, "expires_on": timezone.localdate() + timedelta(days=400)}
    with pytest.raises(RuleError):
        services.post(org, "owner", users["owner"], data)


def test_close_then_edit_is_refused_and_a_hidden_job_stays_hidden(on, org):
    job = make_job(org, status="hidden")
    services.close(job, "owner")
    job.refresh_from_db()
    assert job.status == "hidden"
    with pytest.raises(RuleError):
        services.update(job, "owner", dict(DATA))


@pytest.mark.parametrize(
    "url",
    ["http://x.example.org/a", "javascript:alert(1)", "https://u:p@x.example.org/", "ftp://x.org"],
)
def test_the_apply_link_must_be_plain_https(on, org, users, client, url):
    client.force_login(users["owner"])
    reply = client.post(reverse("jobs:new", kwargs={"org": org.slug}), {**DATA, "apply_url": url})
    assert reply.status_code == 200 and not JobOpening.objects.exists()


def test_a_contact_instead_of_a_link_is_enough_and_one_of_them_is_needed(on, org, users, client):
    client.force_login(users["owner"])
    url = reverse("jobs:new", kwargs={"org": org.slug})
    body = {**DATA, "apply_url": "", "contact": "jobs@pantry.example.org"}
    assert client.post(url, body).status_code == 302
    assert client.post(url, {**body, "contact": ""}).status_code == 200
    assert JobOpening.objects.count() == 1


def test_a_stranger_gets_404_on_manage_pages(on, org, users, client):
    job = make_job(org)
    client.force_login(users["stranger"])
    for name, args in (("manage", {}), ("new", {}), ("edit", {"pk": job.pk})):
        assert (
            client.get(reverse(f"jobs:{name}", kwargs={"org": org.slug, **args})).status_code == 404
        )
    assert (
        client.post(reverse("jobs:close", kwargs={"org": org.slug, "pk": job.pk})).status_code
        == 404
    )


def test_a_viewer_cannot_post_or_close_through_the_pages(on, org, users, client):
    job = make_job(org)
    client.force_login(users["viewer"])
    assert client.get(reverse("jobs:new", kwargs={"org": org.slug})).status_code == 403
    assert (
        client.post(reverse("jobs:close", kwargs={"org": org.slug, "pk": job.pk})).status_code
        == 403
    )


def test_another_nonprofits_job_cannot_be_edited_through_my_address(on, org, users, client):
    other = make_org(users["stranger"], "Other", "Austin")
    job = make_job(other)
    client.force_login(users["owner"])
    assert (
        client.get(reverse("jobs:edit", kwargs={"org": org.slug, "pk": job.pk})).status_code == 404
    )


def test_reports_once_per_member_and_never_for_the_own_team(on, org, users):
    job = make_job(org)
    services.report(users["stranger"], job, "scam")
    services.report(users["stranger"], job, "spam")  # a repeat is silent
    assert JobReport.objects.count() == 1
    with pytest.raises(RuleError):
        services.report(users["owner"], job, "scam")
    with pytest.raises(RuleError):
        services.report(users["viewer"], job, "not-a-reason")


def test_no_table_holds_an_applicant():
    names = {f.name for m in (JobOpening, JobReport) for f in m._meta.get_fields()}
    assert not names & {"applicant", "resume", "cv", "email", "phone", "ip", "session", "visitor"}
