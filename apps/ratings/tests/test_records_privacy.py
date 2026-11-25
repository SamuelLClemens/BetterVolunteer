"""RT1 privacy, the done criterion: no visitor, other member, business, employer, other nonprofit, teammate outside the deciding roles or member of the site's staff ever reads a rating, a red flag or the volunteer's answer to one, on any page, file, export or address; the volunteer and the recording nonprofit's owners, admins and coordinators do."""

import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser
from django.test import Client
from django.urls import reverse

from apps.accounts import services as accounts
from apps.company import config as company_config
from apps.company.models import Employee
from apps.orgs import services as orgs
from apps.orgs.tests.conftest import DETAILS, make_user
from apps.profiles import services as profiles
from apps.ratings import config, records
from apps.ratings.models import VolunteerRecord

from .conftest import MARK, SENTENCE, make_record

pytestmark = pytest.mark.django_db
MARKERS = (MARK, SENTENCE, "Overall 4.5")  # what a record says: its words, the answer, the overall
COMPANY = {
    "join_enabled": True,
    "team_enabled": True,
    "public_enabled": True,
    "team_days_enabled": True,
    "grants_enabled": True,
}


@pytest.fixture
def world(
    rt_on,
    zebra,
    served,
    org,
    owner,
    admin_user,
    coordinator,
    staff_user,
    volunteer,
    second_volunteer,
    stranger,
    rival,
    other_org,
    django_user_model,
    monkeypatch,
):
    """Vera has a rating from Cora and a flag from Olive and answered the flag. Everyone listed in `viewers` must read none of it."""
    rating = make_record(org, volunteer, coordinator, kind="rating")
    flag = make_record(org, volunteer, owner, reason="harassment", reply=SENTENCE)
    handle = profiles.set_visibility(volunteer, "public").handle
    bean = orgs.register(
        make_user(django_user_model, "bea"), {**DETAILS, "name": "Bean Shop", "kind": "business"}
    )
    orgs.review(bean, "approved", None)
    Employee.objects.create(business=other_org, member=volunteer)  # Stan's Corner Cafe holds Vera
    base = company_config.settings()
    monkeypatch.setattr(company_config, "settings", lambda: replace(base, **COMPANY))
    site_staff = django_user_model.objects.create_user(
        "staff1@example.com", display_name="Staffer", is_staff=True
    )
    superuser = django_user_model.objects.create_user(
        "super1@example.com", display_name="Super", is_staff=True, is_superuser=True
    )
    viewers = [
        ("a visitor", None),
        ("another member", second_volunteer),
        ("a business owner", bean.memberships.get(role="owner").user),
        ("an employer", stranger),
        ("another nonprofit's owner", rival.memberships.get(role="owner").user),
        ("a teammate outside the deciding roles", staff_user),
        ("site staff", site_staff),
        ("a superuser", superuser),
    ]
    return SimpleNamespace(
        org=org,
        rival=rival,
        cafe=other_org,
        bean=bean,
        rating=rating,
        flag=flag,
        handle=handle,
        volunteer=volunteer,
        owner=owner,
        admin=admin_user,
        coordinator=coordinator,
        employer=stranger,
        viewers=viewers,
    )


def client_for(user):
    client = Client()
    if user is not None:
        client.force_login(user)
    return client


def leaked(response):
    """The words of a record found anywhere in an answer, whatever its status."""
    body = response.content.decode(errors="ignore")
    return [mark for mark in MARKERS if mark in body]


def team_pages(w):
    slug = {"org": w.org.slug}
    return [
        ("ratings:records", slug),
        ("ratings:rate_volunteer", {**slug, "user_id": w.volunteer.pk}),
        ("ratings:flag_volunteer", {**slug, "user_id": w.volunteer.pk}),
        ("ratings:edit_flag", {**slug, "pk": w.flag.pk}),
    ]


def pages(w):
    """Every page or file where a record could turn up."""
    slug = {"org": w.org.slug}
    return [
        *team_pages(w),
        ("profiles:detail", {"handle": w.handle}),
        ("orgs:page", slug),
        ("orgs:page", {"org": w.rival.slug}),
        ("orgs:page", {"org": w.cafe.slug}),
        ("orgs:page", {"org": w.bean.slug}),
        ("ratings:reviews", slug),
        ("ratings:feedback", slug),
        ("ratings:volunteers", slug),
        ("ratings:mine", {}),
        ("ratings:about_me", {}),
        ("volunteers:list", slug),
        ("volunteers:csv", slug),
        ("volunteers:detail", {**slug, "user_id": w.volunteer.pk}),
        ("company:manage", {"org": w.cafe.slug}),
        ("company:report_csv", {"org": w.cafe.slug}),
        ("company:mine", {"org": w.cafe.slug}),
    ]


def test_nobody_outside_the_audience_reads_a_record_on_any_page(world):
    for who, user in world.viewers:
        client = client_for(user)
        for name, kwargs in pages(world):
            response = client.get(reverse(name, kwargs=kwargs))
            assert response.status_code in (200, 302, 403, 404), (who, name, response.status_code)
            assert not leaked(response), (who, name, leaked(response))


def test_the_employer_pages_were_really_read(world):
    """The sweep above is only worth something if the employer's company pages answer: they do, for the owner."""
    client = client_for(world.employer)
    for name in ("company:manage", "company:report_csv"):
        assert client.get(reverse(name, kwargs={"org": world.cafe.slug})).status_code == 200


def test_the_team_pages_are_not_there_for_anyone_outside_the_deciding_roles(world):
    for who, user in world.viewers:
        client = client_for(user)
        for name, kwargs in team_pages(world):
            status = client.get(reverse(name, kwargs=kwargs)).status_code
            assert status in (302, 404), (who, name, status)  # sign in, or nothing here


def test_nobody_else_can_answer_appeal_or_take_back_a_record(world):
    slug = world.org.slug
    posts = (
        ("ratings:record_reply", {"pk": world.flag.pk}),
        ("ratings:record_appeal", {"pk": world.flag.pk}),
        ("ratings:withdraw_record", {"org": slug, "pk": world.flag.pk}),
    )
    for who, user in world.viewers:
        client = client_for(user)
        for name, kwargs in posts:
            response = client.post(reverse(name, kwargs=kwargs), {"reply": "hijacked"})
            assert response.status_code in (302, 404), (who, name, response.status_code)
    world.flag.refresh_from_db()
    assert world.flag.reply == SENTENCE and world.flag.appealed_at is None


def test_staff_do_not_reach_a_record_nobody_asked_them_to_review(world):
    for user in (world.viewers[-2][1], world.viewers[-1][1]):  # site staff, then a superuser
        client = client_for(user)
        listing = client.get(reverse("admin:ratings_volunteerrecord_changelist"))
        assert not leaked(listing)
        detail = client.get(reverse("admin:ratings_volunteerrecord_change", args=[world.flag.pk]))
        assert detail.status_code in (302, 403, 404) and not leaked(detail)


def test_may_read_is_true_for_the_volunteer_and_the_deciders_of_the_recording_nonprofit_only(world):
    for record in (world.rating, world.flag):
        for person in (world.volunteer, world.owner, world.admin, world.coordinator):
            assert records.may_read(person, record)
        for who, user in world.viewers:
            if user is not None:
                assert not records.may_read(user, record), who
        assert not records.may_read(AnonymousUser(), record)


def test_the_volunteer_and_the_team_do_read_it(world):
    mine = client_for(world.volunteer).get(reverse("ratings:about_me")).content.decode()
    assert SENTENCE in mine and "Zebra harassment" in mine and "Overall 4.5" in mine
    for person in (world.owner, world.admin, world.coordinator):
        page = client_for(person).get(reverse("ratings:records", kwargs={"org": world.org.slug}))
        text = page.content.decode()
        assert page.status_code == 200 and SENTENCE in text and "Zebra harassment" in text


def test_exports_hold_only_the_persons_own_records(world):
    mine = accounts.export_data(world.volunteer)["nonprofit_records"]
    assert len(mine["about_me"]) == 2 and mine["written_by_me"] == []
    json.dumps(mine)
    written = accounts.export_data(world.coordinator)["nonprofit_records"]
    assert len(written["written_by_me"]) == 1 and written["about_me"] == []
    for _who, user in world.viewers:
        if user is not None:
            data = accounts.export_data(user)["nonprofit_records"]
            if user not in (world.owner, world.coordinator):
                assert data == {"about_me": [], "written_by_me": []}


def test_while_the_switch_is_off_even_the_volunteer_and_the_team_read_nothing(world, monkeypatch):
    monkeypatch.setattr(config, "volunteer_ratings_enabled", lambda: False)
    for person in (world.volunteer, world.owner, world.coordinator):
        assert not records.may_read(person, world.flag)
    assert records.about(world.volunteer) == []
    assert client_for(world.volunteer).get(reverse("ratings:about_me")).status_code == 404
    slug = {"org": world.org.slug}
    assert (
        client_for(world.coordinator).get(reverse("ratings:records", kwargs=slug)).status_code
        == 404
    )
    assert VolunteerRecord.objects.count() == 2  # nothing was deleted: OFF hides, it does not erase


def test_deleting_the_volunteer_deletes_their_records_and_deleting_the_author_unsigns_the_nonprofits(
    rt_on, served, org, admin_user, owner, volunteer
):
    by_adam = make_record(org, volunteer, admin_user, reason="no_show")
    make_record(org, volunteer, owner, reason="lateness")
    admin_user.delete()
    by_adam.refresh_from_db()
    assert by_adam.author is None and by_adam.org == org  # the nonprofit keeps its record, unsigned
    volunteer.delete()
    assert (
        not VolunteerRecord.objects.exists()
    )  # the volunteer's account takes every record about them
