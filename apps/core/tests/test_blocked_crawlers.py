"""The blocked crawler (incident of 2026-11): meta-externalagent answers 403 on every page without one database query, may still read robots.txt (which names it), and every other visitor, the Facebook link preview included, is untouched."""

import pytest

from apps.core import crawlers

pytestmark = pytest.mark.django_db

META = "Mozilla/5.0 (compatible; meta-externalagent/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler))"
INDEXER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36 (compatible; meta-webindexer/1.1)"
PREVIEW = "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)"
BROWSER = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"
)


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/en/",
        "/en/nonprofits/US/871421968/",
        "/en/login/?next=/en/join/",
        "/sitemap.xml",
        "/static/x.css",
    ],
)
def test_the_crawler_gets_403_with_no_database_query(client, django_assert_num_queries, path):
    with django_assert_num_queries(0):
        response = client.get(path, HTTP_USER_AGENT=META)
    assert response.status_code == 403
    assert response["Content-Type"].startswith("text/plain")


def test_the_indexer_that_looks_like_a_browser_is_turned_away_too(
    client, django_assert_num_queries
):
    with django_assert_num_queries(0):
        response = client.get("/es/nonprofits/US/871421968/", HTTP_USER_AGENT=INDEXER)
    assert response.status_code == 403
    assert (
        "User-agent: meta-webindexer\nDisallow: /\n" in client.get("/robots.txt").content.decode()
    )


def test_the_crawler_is_turned_away_on_every_method_and_in_any_case(client):
    assert client.post("/en/join/", HTTP_USER_AGENT=META).status_code == 403
    assert client.get("/en/", HTTP_USER_AGENT=META.upper()).status_code == 403


def test_the_crawler_may_still_read_robots_txt(client):
    response = client.get("/robots.txt", HTTP_USER_AGENT=META)
    assert response.status_code == 200
    assert "User-agent: meta-externalagent\nDisallow: /\n" in response.content.decode()


@pytest.mark.parametrize("agent", [PREVIEW, BROWSER, "", None])
def test_everyone_else_is_untouched(client, agent):
    extra = {} if agent is None else {"HTTP_USER_AGENT": agent}
    assert client.get("/en/", **extra).status_code == 200


def test_the_listed_agents_are_lower_case_and_the_link_preview_is_not_one_of_them():
    assert all(name == name.lower() for name in crawlers.BLOCKED_AGENTS)
    assert not crawlers.is_blocked(PREVIEW) and not crawlers.is_blocked(None)
