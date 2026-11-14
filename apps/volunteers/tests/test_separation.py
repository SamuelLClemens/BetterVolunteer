"""Countries stay apart (NP2, docs/MASTER-PLAN.md 6.1): with BV_COUNTRY set, another country's volunteer list, waiting list and one-tap page answer 404 as if they did not exist, while the same pages of this country open."""

import pytest
from django.test import Client
from django.urls import reverse

from apps.orgs import services as orgs
from apps.orgs.tests.conftest import DETAILS
from apps.volunteers import stats, tokens

from .conftest import make_day, make_user, sign_up

pytestmark = pytest.mark.django_db


@pytest.fixture
def israeli(django_user_model):
    """An approved nonprofit in Israel with an owner, a full day with one volunteer in it."""
    boss = make_user(django_user_model, "iris")
    created = orgs.register(boss, {**DETAILS, "name": "Haifa Pantry", "country": "IL"})
    orgs.review(created, "approved", None)
    day = make_day(created, country="IL", capacity=1)
    walker = make_user(django_user_model, "ilan")
    sign_up(walker, day)
    return {"org": created, "owner": boss, "day": day, "walker": walker}


@pytest.fixture
def american(org, owner, volunteer):
    day = make_day(org, capacity=1)
    sign_up(volunteer, day)
    return {"org": org, "owner": owner, "day": day, "walker": volunteer}


def reach(settings, code, side, name, **kwargs):
    settings.BV_COUNTRY = code
    client = Client()
    client.force_login(side["owner"])
    return client.get(reverse(name, kwargs=kwargs))


@pytest.mark.parametrize(
    ("code", "mine", "other"), [("US", "american", "israeli"), ("IL", "israeli", "american")]
)
def test_the_other_countrys_pages_answer_404(settings, request, code, mine, other):
    mine, other = request.getfixturevalue(mine), request.getfixturevalue(other)
    for side, status in ((mine, 200), (other, 404)):
        assert (
            reach(settings, code, side, "volunteers:list", org=side["org"].slug).status_code
            == status
        )
        listing = reach(
            settings,
            code,
            side,
            "volunteers:detail",
            org=side["org"].slug,
            user_id=side["walker"].pk,
        )
        assert listing.status_code == status
        token = tokens.make(side["walker"].pk, side["day"].pk)
        cannot = reach(settings, code, side, "volunteers:cannot", pk=side["day"].pk, token=token)
        assert cannot.status_code == (200 if status == 200 else 404)
        assert reach(settings, code, side, "events:detail", pk=side["day"].pk).status_code == status
    client = Client()
    client.force_login(other["walker"])
    settings.BV_COUNTRY = code
    assert (
        client.post(reverse("volunteers:wait", kwargs={"pk": other["day"].pk})).status_code == 404
    )


def test_one_country_lists_only_its_own_people(american, israeli):
    assert set(stats.roster(american["org"]).people) == {american["walker"].pk}
    assert set(stats.roster(israeli["org"]).people) == {israeli["walker"].pk}
