"""EV1 on Find: a reported proposed day stays off the list, the month view and the counts until staff restore it, as it does on every other list."""
# ruff: noqa: F811  (the proposal fixtures are imported, then named as parameters)

import pytest
from django.urls import reverse

from apps.nearme.find import query
from apps.proposals import services
from apps.proposals.models import Proposal
from apps.proposals.tests.conftest import (  # noqa: F401  (fixtures shared with the proposal tests)
    accepted,
    adult,
    coordinator,
    member_of,
    org,
    staff_user,
    switch_on,
    volunteer,
)

pytestmark = pytest.mark.django_db


def _pages(client, day):
    client.cookies["bv_market"] = "US"
    url = reverse("nearme:find")
    month = day.starts_at.strftime("%Y-%m")
    listing = client.get(url, {"tab": "opportunities"}).content.decode()
    grid = client.get(url, {"tab": "opportunities", "view": "month", "month": month}).content
    return listing, grid.decode()


def test_a_hidden_proposed_day_is_off_find_until_restored(
    switch_on,
    client,
    adult,
    org,
    coordinator,
):
    day = accepted(adult, org, member_of(org, coordinator))
    assert day in query.base("US")
    assert all(day.title in page for page in _pages(client, day))

    Proposal.objects.filter(event=day).update(hidden=True)  # what a report does
    assert day not in query.base("US")
    assert day not in query.base("US", upcoming=False, cancelled=True)  # the month view's rows
    assert all(day.title not in page for page in _pages(client, day))

    services.restore(Proposal.objects.get(event=day))
    assert day in query.base("US")
