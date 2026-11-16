"""JobPosting structured data for a paid job opening (NP2 part 2): absent while its switch in data/jobs.json is off, with the required fields once it is on, and never on an opening that is not live."""

import json
import re
from dataclasses import replace

import pytest
from django.urls import reverse

from apps.jobs import config

from .conftest import make_job


@pytest.fixture
def posting_on(monkeypatch):
    shipped = replace(config.settings(), enabled=True, structured_data=True)
    monkeypatch.setattr(config, "settings", lambda: shipped)


def posting_of(html):
    match = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    return json.loads(match.group(1)) if match else None


def detail(job):
    return reverse("jobs:detail", args=[job.pk])


def test_no_job_posting_while_its_switch_is_off(client, org, on):
    job = make_job(org)
    assert posting_of(client.get(detail(job)).content.decode()) is None


def test_the_posting_has_the_required_fields_when_switched_on(client, org, posting_on):
    job = make_job(org, title="Pantry lead", kind="part_time")
    data = posting_of(client.get(detail(job)).content.decode())
    assert data["@type"] == "JobPosting" and data["title"] == "Pantry lead"
    assert data["description"] and data["datePosted"] and data["validThrough"]
    assert data["hiringOrganization"]["name"] == org.name
    assert data["jobLocation"]["@type"] == "Place" and data["employmentType"] == "PART_TIME"


def test_a_remote_opening_has_no_place(client, org, posting_on):
    job = make_job(org, remote=True)
    data = posting_of(client.get(detail(job)).content.decode())
    assert data["jobLocationType"] == "TELECOMMUTE" and "jobLocation" not in data


def test_a_closed_opening_has_no_posting_even_for_its_team(client, org, posting_on):
    job = make_job(org, status="closed")
    client.force_login(org.memberships.first().user)
    response = client.get(detail(job))
    assert response.status_code == 200 and posting_of(response.content.decode()) is None
