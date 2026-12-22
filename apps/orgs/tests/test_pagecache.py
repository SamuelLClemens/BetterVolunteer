"""The short memory for unclaimed nonprofit pages (BV-CHEAP): a repeat visit costs no database query on either country's site, and nothing personal, no form and no wrong language, country or host ever comes out of it."""

import pytest
from django.core.cache import caches

from .test_listed import FOOD_BANK, IL_AMUTA, claim_for, listed

SITES = [("US", FOOD_BANK), ("IL", IL_AMUTA)]
SPANISH = "/es" + "/nonprofits/US/990000001/"


@pytest.fixture(autouse=True)
def memory_on(settings):
    settings.REGISTER_PAGE_SECONDS = 300
    settings.REGISTER_HITS_PER_HOUR = 0


def kept():
    return len(caches["pages"]._cache)


@pytest.fixture
def plain(client):
    """A visit as a crawler makes it: no cookie is ever sent back."""

    def get(path, **extra):
        client.cookies.clear()
        return client.get(path, **extra)

    return get


@pytest.mark.parametrize(("country", "number"), SITES)
@pytest.mark.parametrize("own_site", [True, False])
def test_a_repeat_visit_costs_no_database_query(
    plain, us_registry, il_registry, settings, django_assert_num_queries, country, number, own_site
):
    settings.BV_COUNTRY = country if own_site else ""
    page = listed(number, country)
    first = plain(page)
    assert first.status_code == 200 and kept() == 1
    with django_assert_num_queries(0):
        second = plain(page)
    assert second.status_code == 200
    assert second.content == first.content
    assert dict(second.items()) == dict(first.items())
    assert not second.cookies


@pytest.mark.parametrize("cookie", ["sessionid", "bv_market", "csrftoken"])
def test_a_visitor_with_a_cookie_neither_fills_nor_reads_the_memory(client, us_registry, cookie):
    client.cookies[cookie] = "US"
    client.get(listed())
    assert kept() == 0


def test_a_signed_in_person_gets_their_own_page_and_leaves_nothing_behind(
    client, us_registry, owner
):
    anonymous = client.get(listed())
    assert kept() == 1
    client.force_login(owner)
    own = client.get(listed())
    assert own.wsgi_request.user == owner
    assert own.content != anonymous.content
    assert kept() == 1
    client.logout()
    client.cookies.clear()
    assert client.get(listed()).content == anonymous.content


def test_languages_do_not_share_a_page(plain, us_registry):
    page = listed()  # read once: a Spanish visit leaves this thread's own links in Spanish
    english, spanish = plain(page), plain(SPANISH)
    assert 'lang="en"' in english.content.decode() and 'lang="es"' in spanish.content.decode()
    assert plain(SPANISH).content == spanish.content
    assert plain(page).content == english.content


def test_markets_do_not_share_a_page(plain, us_registry):
    plain(listed(), HTTP_ACCEPT_LANGUAGE="en-US")
    plain(listed(), HTTP_ACCEPT_LANGUAGE="he-IL")
    assert kept() == 2


def test_hosts_and_schemes_do_not_share_a_page(plain, us_registry):
    plain(listed(), HTTP_HOST="testserver")
    plain(listed(), HTTP_HOST="localhost")
    plain(listed(), HTTP_HOST="localhost", secure=True)
    assert kept() == 3


def test_another_country_site_answers_404_even_when_the_page_is_kept(plain, il_registry, settings):
    page = listed(IL_AMUTA, "IL")
    assert plain(page).status_code == 200
    settings.BV_COUNTRY = "US"
    assert plain(page).status_code == 404


@pytest.mark.parametrize("ending", ["hours/", "message/", "removal/", "?a=1"])
def test_forms_and_addresses_with_a_query_are_never_kept(plain, us_registry, ending):
    plain(listed() + ending)
    assert kept() == 0


def test_a_missing_page_and_a_claimed_one_are_never_kept(plain, us_registry, org):
    assert plain(listed("123456789")).status_code == 404
    claim_for(org)
    assert plain(listed()).status_code == 302
    assert kept() == 0


def test_head_and_post_are_not_answered_from_the_memory(client, us_registry):
    client.get(listed())
    (key,) = caches["pages"]._cache
    caches["pages"].set(key.split(":", 2)[2], (b"from memory", {"X-Kept": "1"}), 300)
    assert client.get(listed())["X-Kept"] == "1"
    assert client.post(listed()).status_code == 405
    assert "X-Kept" not in client.head(listed())


def test_the_country_site_is_part_of_the_key(rf, settings):
    from apps.orgs.pagecache import _key

    keys = set()
    for settings.BV_COUNTRY in ("", "US", "IL"):
        request = rf.get("/en/nonprofits/US/990000001/")
        request._bv_market = "US"  # the same market each time, so only the site differs
        keys.add(_key(request))
    assert len(keys) == 3


def test_a_response_with_a_form_token_or_a_cookie_is_never_kept(rf, settings):
    from django.http import HttpResponse
    from django.middleware.csrf import get_token

    from apps.orgs.pagecache import remembered

    def with_token(request):
        return HttpResponse(get_token(request))

    def with_cookie(request):
        response = HttpResponse("x")
        response.set_cookie("a", "b")
        return response

    for view in (with_token, with_cookie):
        remembered(view)(rf.get("/x/"))
    assert kept() == 0


def test_zero_turns_the_memory_off(plain, us_registry, settings):
    settings.REGISTER_PAGE_SECONDS = 0
    plain(listed())
    assert kept() == 0
