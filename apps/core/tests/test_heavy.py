"""The brake on heavy visitors (BV-CHEAP): one visitor over the limit, or all declared bots together, get 429 with no database query; Google, link previews, forms and every other page are untouched."""

import pytest
from django.conf import settings as django_settings
from django.http import HttpResponse
from django.test import RequestFactory

from apps.core import heavy

BROWSER = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"
)
CUBOT = "Mozilla/5.0 (Linux; Android 11; CUBOT NOTE 20) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36"
WELCOME = [
    "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "Googlebot-Image/1.0",
    "Mozilla/5.0 (compatible; Google-InspectionTool/1.0;)",
    "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
    "facebookexternalhit/1.1 Facebot Twitterbot/1.0",
    "WhatsApp/2.23.20.0",
    "Twitterbot/1.0",
    "LinkedInBot/1.0 (compatible; Mozilla/5.0; +http://www.linkedin.com)",
    "Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)",
    "TelegramBot (like TwitterBot)",
    "Mozilla/5.0 (compatible; Discordbot/2.0; +https://discordapp.com)",
    "Mozilla/5.0 (compatible; redditbot/1.0; +http://www.reddit.com/feedback)",
    "Mozilla/5.0 (compatible; Pinterestbot/1.0; +http://www.pinterest.com/bot.html)",
    "http.rb/5.1.1 (Mastodon/4.2.0; +https://social.example.com/)",
    "Iframely/1.3.1 (+https://iframely.com/docs/about)",
    "Mozilla/5.0 (compatible; Embedly/0.2; +http://support.embed.ly/)",
    "Viber/13.3.0 (+http://www.viber.com)",
    "Mozilla/5.0 (Windows NT 6.1; WOW64) SkypeUriPreview Preview/0.5",
]
BOTS = [
    "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
    "Mozilla/5.0 (compatible; GPTBot/1.2; +https://openai.com/gptbot)",
    "GoogleOther",
    "python-requests/2.32",
    "curl/8.4.0",
    "SomeSpider/1.0",
    "Mozilla/5.0 (compatible; facebookcatalog/1.0; +http://example.com)",
    "",
    "   ",
]
PAGE = "/en/nonprofits/US/990000001/"


@pytest.fixture(autouse=True)
def small_limits(settings):
    settings.REGISTER_HITS_PER_HOUR = 3
    settings.REGISTER_BOT_HITS_PER_DAY = 4
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = 1


def visit(path=PAGE, agent=BROWSER, method="get", ip="203.0.113.7", **extra):
    """One request through the brake alone, as Cloud Run would hand it over; 200 means it was let through."""
    request = getattr(RequestFactory(), method)(
        path, HTTP_USER_AGENT=agent, HTTP_X_FORWARDED_FOR=ip, REMOTE_ADDR="169.254.1.1", **extra
    )
    return heavy.HeavyVisitorMiddleware(lambda _request: HttpResponse("ok"))(request)


def statuses(times, **how):
    return [visit(**how).status_code for _ in range(times)]


def test_a_visitor_over_the_limit_waits_until_the_window_ends(monkeypatch):
    monkeypatch.setattr(heavy, "_now", lambda: 7200 + 600)
    assert statuses(4) == [200, 200, 200, 429]
    refused = visit()
    assert refused["Retry-After"] == "3000"
    assert refused["Cache-Control"] == "no-store"
    assert refused["Content-Type"].startswith("text/plain")
    monkeypatch.setattr(heavy, "_now", lambda: 7200 + 3600)
    assert visit().status_code == 200


def test_another_visitor_is_not_slowed_down():
    assert statuses(4)[-1] == 429
    assert visit(ip="203.0.113.8").status_code == 200


def test_an_address_the_visitor_wrote_itself_does_not_start_a_new_count():
    answers = [visit(ip=f"198.51.100.{n}, 203.0.113.7").status_code for n in range(4)]
    assert answers == [200, 200, 200, 429]


def test_ipv6_addresses_of_one_home_count_together():
    answers = [visit(ip=f"2001:db8:1:2::{n}").status_code for n in range(1, 5)]
    assert answers == [200, 200, 200, 429]


@pytest.mark.parametrize("agent", WELCOME)
def test_google_and_link_previews_are_never_slowed_down(agent):
    assert statuses(5, agent="SomeSpider/1.0")[-1] == 429  # the bots' allowance is used up
    assert set(statuses(20, agent=agent)) == {200}


@pytest.mark.parametrize("agent", BOTS)
def test_declared_bots_share_one_count_whatever_their_address(agent):
    answers = [visit(agent=agent, ip=f"203.0.113.{n}").status_code for n in range(1, 6)]
    assert answers == [200, 200, 200, 200, 429]
    assert visit(agent="AnotherBot/1.0").status_code == 429
    assert visit(ip="203.0.113.99").status_code == 200  # a person is not in that count


def test_the_owner_of_a_cubot_phone_is_a_person():
    assert statuses(5, agent=BOTS[0])[-1] == 429
    assert visit(agent=CUBOT).status_code == 200


def test_a_form_is_never_refused():
    assert statuses(4)[-1] == 429
    assert visit(path=PAGE + "message/", method="post").status_code == 200


def test_a_cookie_does_not_lift_the_limit():
    assert statuses(4, HTTP_COOKIE="sessionid=made-up")[-1] == 429


@pytest.mark.parametrize(
    "path",
    [
        "/es/nonprofits/US/990000001/",
        "/zh-hans/nonprofits/IL/589990019/",
        "/nonprofits/US/990000001/",
        "/en/nonprofits/US/990000001/hours/",
        "/en/nonprofits/US/990000001/removal/",
        "/en/nonprofits/US/990000001/message/",
        "/en/nonprofits/US/browse/",
        "/en/nonprofits/US/990000001",
    ],
)
def test_every_address_of_a_register_entry_counts(path):
    assert statuses(4, path=path)[-1] == 429


@pytest.mark.parametrize(
    "path", ["/en/", "/en/nonprofits/", "/en/nonprofits/find/", "/en/login/", "/robots.txt"]
)
def test_other_pages_are_never_counted(path):
    assert set(statuses(10, path=path)) == {200}


def test_zero_turns_a_limit_off(settings):
    settings.REGISTER_HITS_PER_HOUR = settings.REGISTER_BOT_HITS_PER_DAY = 0
    assert set(statuses(10)) == {200}
    assert set(statuses(10, agent=BOTS[0])) == {200}


def test_an_unknown_address_is_let_through(monkeypatch):
    def refuse(_request):
        raise heavy.PermissionDenied

    monkeypatch.setattr(heavy, "get_ip", refuse)
    assert set(statuses(10)) == {200}


@pytest.mark.django_db
def test_a_refused_visit_costs_no_database_query(client, django_assert_num_queries):
    for _ in range(3):
        client.get(PAGE, HTTP_USER_AGENT=BROWSER)
    with django_assert_num_queries(0):
        refused = client.get(PAGE, HTTP_USER_AGENT=BROWSER)
    assert refused.status_code == 429


def test_the_counters_and_pages_are_not_in_the_database():
    for alias in ("counters", "pages"):
        assert django_settings.CACHES[alias]["BACKEND"].endswith("LocMemCache")
    places = [django_settings.CACHES[alias]["LOCATION"] for alias in ("counters", "pages")]
    assert len(set(places)) == 2


def test_no_address_is_kept_in_the_clear():
    from django.core.cache import caches

    visit()
    assert caches["counters"]._cache
    assert not any("203.0.113" in key for key in caches["counters"]._cache)
