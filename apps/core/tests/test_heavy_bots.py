"""Declared bots share a daily allowance on every page (BV-CRAWL2); people, Google, link previews, forms, calendar apps and the few fixed addresses are never refused by it; crawlers are kept off the calendar's date addresses."""

import importlib.util
import io
import re

import pytest

from apps.accounts.tests.client_address import ROOT
from apps.core import heavy, seo
from apps.core.tests.test_heavy import BROWSER, WELCOME, visit
from apps.core.tests.test_robots_sitemap import blocked, rules_of
from apps.events.tests.conftest import make_day
from apps.orgs.tests.conftest import make_user, org, owner, staff_user  # noqa: F401  (fixtures)

BOT = "SomeSpider/1.0"
PAGES = ["/en/calendar/?view=week&date=2027-03-01", "/en/find/", "/en/join/"]
CALENDAR_APPS = [
    "Google-Calendar-Importer",
    "Mozilla/5.0 (compatible; GoogleCalendarBot; +http://www.google.com/)",
    "iOS/17.0 (21A329) dataaccessd/1.0",
    "Microsoft Outlook 16.0",
]


@pytest.fixture(autouse=True)
def small_limit(settings):
    settings.BOT_PAGES_PER_DAY = 3
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = 1


def use_up():
    assert [visit("/en/find/", agent=BOT).status_code for _ in range(4)] == [200, 200, 200, 429]


@pytest.mark.django_db
def test_a_bot_over_the_limit_costs_no_query_while_others_get_the_page(
    client,
    django_assert_num_queries,
    org,  # noqa: F811
):
    make_day(org)
    pages = [*PAGES, f"/en/o/{org.slug}/"]
    use_up()
    for path in pages:
        with django_assert_num_queries(0):
            refused = client.get(path, HTTP_USER_AGENT="OtherBot/2.0")
        assert refused.status_code == 429, path
        assert int(refused["Retry-After"]) > 0, path
        for agent in (BROWSER, WELCOME[0], WELCOME[3]):
            assert client.get(path, HTTP_USER_AGENT=agent).status_code == 200, (path, agent)


def test_all_declared_bots_share_the_count_and_the_window_ends(monkeypatch):
    monkeypatch.setattr(heavy, "_now", lambda: heavy.DAY * 10 + 100)
    agents = ["OneBot/1.0", "curl/8.4.0", "", "python-requests/2.32"]
    answers = [
        visit("/en/calendar/", agent=a, ip=f"203.0.113.{n}").status_code
        for n, a in enumerate(agents)
    ]
    assert answers == [200, 200, 200, 429]
    assert visit("/en/calendar/", agent=BOT)["Retry-After"] == str(heavy.DAY - 100)
    monkeypatch.setattr(heavy, "_now", lambda: heavy.DAY * 11)
    assert visit("/en/calendar/", agent=BOT).status_code == 200


def test_people_are_never_counted():
    assert {visit("/en/find/").status_code for _ in range(20)} == {200}
    assert visit("/en/find/", agent=BOT).status_code == 200


@pytest.mark.parametrize("agent", WELCOME)
def test_google_and_link_previews_are_not_counted(agent):
    use_up()
    assert visit("/en/find/", agent=agent).status_code == 200


@pytest.mark.parametrize(
    "path",
    [
        "/health",
        "/robots.txt",
        "/sitemap.xml",
        "/sitemap-pages-1.xml",
        "/sitemap-register-12.xml",
        "/static/css/bundle.css",
        "/images/0123456789abcdef/",
        "/favicon.ico",
        "/manifest.webmanifest",
        "/sw.js",
        "/version.json",
        "/.well-known/security.txt",
        "/en/offline/",
        "/zh-hans/offline/",
        "/en/calendar/us.ics",
        "/he/calendar/il.ics",
        "/calendar/us.ics",
    ],
)
def test_the_fixed_addresses_are_never_refused_nor_counted(path):
    assert {visit(path, agent=BOT).status_code for _ in range(10)} == {200}
    use_up()
    assert visit(path, agent=BOT).status_code == 200


@pytest.mark.parametrize("agent", CALENDAR_APPS)
def test_calendar_apps_always_get_the_feed(agent):
    use_up()
    assert visit("/en/calendar/us.ics?cause=food", agent=agent).status_code == 200


@pytest.mark.parametrize(
    "path",
    [
        "/en/",
        "/en/calendar/",
        "/en/opportunities/12/",
        "/en/o/riverside-pantry/",
        "/en/a-page-added-later/",
        "/en/healthy/",
        "/en/o/static/",
        "/en/opportunities/12/day.ics",
    ],
)
def test_every_other_page_counts(path):
    use_up()
    assert visit(path, agent=BOT).status_code == 429


def test_a_form_is_never_refused():
    use_up()
    assert visit("/en/join/", agent=BOT, method="post").status_code == 200


def test_zero_turns_the_limit_off(settings):
    settings.BOT_PAGES_PER_DAY = 0
    assert {visit("/en/find/", agent=BOT).status_code for _ in range(20)} == {200}


def test_a_register_visit_counts_against_both_limits(settings):
    settings.REGISTER_BOT_HITS_PER_DAY = 2
    register = "/en/nonprofits/US/990000001/"
    assert [visit(register, agent=BOT).status_code for _ in range(3)] == [200, 200, 429]
    assert visit("/en/find/", agent=BOT).status_code == 200  # the third of the shared three
    assert visit("/en/find/", agent=BOT).status_code == 429


def test_the_register_stays_closed_to_bots_once_the_shared_allowance_is_used():
    use_up()
    assert visit("/en/nonprofits/US/990000001/", agent=BOT).status_code == 429


@pytest.mark.django_db
@pytest.mark.parametrize("language", ["en", "he"])
def test_robots_closes_the_calendar_date_addresses_only(client, language):
    rules = rules_of(client)
    for query in ("view=week", "date=2027-03-01", "day=2027-03-01", "month=2027-03", "mine=1"):
        assert blocked(f"/{language}/calendar/?{query}", rules), query
    assert not blocked(f"/{language}/calendar/", rules)
    assert not blocked(f"/{language}/calendar/us.ics", rules)
    assert not blocked(f"/{language}/calendar/us.ics?cause=food", rules)
    assert "/*/calendar/?" in seo.disallowed()


@pytest.mark.django_db
@pytest.mark.parametrize("country", ["US", "IL"])
@pytest.mark.parametrize("view", ["month", "week", "day", "agenda"])
def test_calendar_links_to_other_dates_are_nofollow(client, org, country, view):  # noqa: F811
    make_day(org, country=country)
    page = client.get(
        f"/en/calendar/?country={country}&view={view}&cause=food", HTTP_USER_AGENT=BROWSER
    )
    assert page.status_code == 200
    main = re.search(r"<main.*</main>", page.content.decode(), re.S).group(0)
    links = re.findall(r"<a\s[^>]*>", main)  # the header's language menu is not a date link
    queried = [a for a in links if re.search(r'href="(?:[^"]*/calendar/)?\?', a)]
    assert queried
    assert not [a for a in queried if "nofollow" not in a]


def smoke_agent(monkeypatch):
    """The agent scripts/smoke.py really sends: its request is caught at the opener, which adds urllib's own name when the script sets none."""
    spec = importlib.util.spec_from_file_location("smoke_agent", ROOT / "scripts" / "smoke.py")
    smoke = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(smoke)
    sent = []
    default = dict(smoke.urllib.request.build_opener().addheaders)["User-agent"]

    class Opener:
        def open(self, request, timeout):
            sent.append(request.get_header("User-agent", default))
            answer = io.BytesIO(b"ok")
            answer.status, answer.headers = 200, {}
            return answer

    with monkeypatch.context() as patched:
        patched.setattr(smoke.urllib.request, "build_opener", lambda *handlers: Opener())
        smoke.fetch("http://testserver", "/health", False)
    return sent[0]


@pytest.mark.django_db
def test_our_smoke_test_is_not_refused_when_the_allowance_is_used_up(client, monkeypatch):
    agent = smoke_agent(monkeypatch)
    use_up()
    for path in ("/en/", "/en/find/"):
        assert client.get(path, HTTP_USER_AGENT=agent).status_code == 200, (path, agent)
