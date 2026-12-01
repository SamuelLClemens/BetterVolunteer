"""M1 on the Log hours form: the choices and the sent form follow the visitor's market, never the other country's nonprofits."""

import pytest
from django.urls import reverse

from apps.hours.models import HourEntry
from apps.orgs.models import Organization

from .test_pages import form


@pytest.fixture
def il_org(org):
    """An approved Israeli nonprofit beside the USA one the `org` fixture makes."""
    return Organization.objects.create(
        name="Example Haifa Cleanup", kind="nonprofit", status="approved", country="IL"
    )


def page(client, market):
    client.cookies["bv_market"] = market
    return client.get(reverse("hours:new"))


def test_the_chosen_form_lists_no_nonprofit_of_the_other_country(client, org, il_org, volunteer):
    client.force_login(volunteer)
    for market, own, other in (("US", org, il_org), ("IL", il_org, org)):
        choices = page(client, market).context["form"].fields["org"].queryset
        assert list(choices) == [own] and other not in choices


def test_a_post_naming_the_other_countrys_nonprofit_is_refused(client, org, il_org, volunteer):
    client.force_login(volunteer)
    client.cookies["bv_market"] = "US"
    response = client.post(reverse("hours:new"), form(il_org))
    assert response.status_code == 200 and "Select a valid choice" in response.content.decode()
    assert not HourEntry.objects.exists()
    client.post(reverse("hours:new"), form(org))
    assert HourEntry.objects.get().org == org


def test_the_search_link_of_the_other_country_does_not_choose_it(client, org, il_org, volunteer):
    client.force_login(volunteer)
    client.cookies["bv_market"] = "US"
    context = client.get(f"{reverse('hours:new')}?org={il_org.slug}").context
    assert context["chosen"] is None


def test_the_member_home_form_follows_the_market(client, org, il_org, volunteer):
    client.force_login(volunteer)
    client.cookies["bv_market"] = "IL"
    choices = client.get(reverse("home:index")).context["log_form"].fields["org"].queryset
    assert list(choices) == [il_org]
