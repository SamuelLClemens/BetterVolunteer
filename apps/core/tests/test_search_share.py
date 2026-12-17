"""Search and share (L4): every public page carries a description of its own, a canonical link, its versions in the live languages and the default, and the Open Graph and Twitter tags with the 1200 by 630 image; each is said once; a missing page carries none; the address is the main address where one is set; the live languages come from one function."""

import struct
from pathlib import Path

import pytest
from django.conf import settings
from django.template import Context, Template, TemplateSyntaxError
from django.urls import reverse
from django.utils import translation

from apps.core import languages, seo
from apps.events.tests.conftest import make_day
from apps.profiles import services as profiles

from .head import Head

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.usefixtures("he_live"),
]  # two live languages (data/languages.json has Hebrew as a draft)

SITE_DEFAULT = "A network of volunteers, nonprofits and businesses empowering community service"
PUBLIC = [
    "pages:home",
    "pages:nonprofits",
    "pages:businesses",
    "pages:privacy",
    "pages:levels",
    "pages:plans",
    "events:list",
    "nearme:find",
    "rewards:perks",
    "rewards:donate",
    "measures:impact",
    "waitlist:join",
    "accounts:login",
    "accounts:join",
]
LOCALES = {"en": "en_US", "he": "he_IL"}
PREVIEW = Path(settings.BASE_DIR) / "apps" / "core" / "static" / "core" / "img" / "og-card.png"


def address(name, code="en", **kwargs):
    with translation.override(code):
        return reverse(name, kwargs=kwargs or None)


def head_of(client, url):
    response = client.get(url)
    assert response.status_code == 200, url
    return Head(response.content.decode())


def assert_tags(head, url, code="en", base="http://testserver"):
    assert head.link("canonical") == base + url
    assert head.meta["description"]
    assert (
        head.meta["og:description"] == head.meta["twitter:description"] == head.meta["description"]
    )
    assert head.meta["og:title"] == head.meta["twitter:title"] == head.title
    assert head.meta["og:url"] == base + url
    assert head.meta["og:type"] == "website"
    assert head.meta["og:image"] == head.meta["twitter:image"]
    assert head.meta["og:image"].startswith(base + "/static/core/img/og-card")
    assert (head.meta["og:image:width"], head.meta["og:image:height"]) == ("1200", "630")
    assert head.meta["og:image:alt"] and head.meta["twitter:image:alt"]
    assert head.meta["twitter:card"] == "summary_large_image"
    assert head.meta["og:locale"] == LOCALES[code]
    for key in ("description", "og:title", "og:description", "og:image", "twitter:card"):
        assert head.counts[key] == 1, key  # said once, never twice
    versions = head.alternates()
    assert set(versions) == {
        "en",
        "he",
        "x-default",
    }  # live languages and the default, nothing else
    assert versions["en"] == base + url.replace(f"/{code}/", "/en/", 1)
    assert versions["he"] == base + url.replace(f"/{code}/", "/he/", 1)
    assert versions["x-default"] == versions["en"]


@pytest.mark.parametrize("code", ["en", "he"])
@pytest.mark.parametrize("name", PUBLIC)
def test_every_public_page_carries_the_tags(client, name, code):
    url = address(name, code)
    assert_tags(head_of(client, url), url, code)


def test_a_page_of_an_organisation_a_day_and_its_reviews_carry_them_too(client, org):
    day = make_day(org)
    for url in (
        address("orgs:page", org=org.slug),
        address("events:detail", pk=day.pk),
        address("ratings:reviews", org=org.slug),
    ):
        assert_tags(head_of(client, url), url)


def test_every_public_page_says_something_of_its_own(client):
    said = {}
    for name in PUBLIC:
        said[name] = head_of(client, address(name)).meta["description"]
    assert len(set(said.values())) == len(PUBLIC), said
    assert SITE_DEFAULT not in said.values()


def test_the_canonical_link_leaves_out_the_query_string_and_so_do_the_language_versions(client):
    head = head_of(client, "/en/opportunities/?q=park&cause=food")
    assert head.link("canonical") == "http://testserver/en/opportunities/"
    assert head.alternates()["he"] == "http://testserver/he/opportunities/"
    assert head.meta["og:url"] == "http://testserver/en/opportunities/"


def test_the_main_address_is_used_where_one_is_set(client, settings):
    settings.WEBAUTHN_RP_ID = "bettervolunteer.org"
    head = head_of(client, "/he/")
    assert head.link("canonical") == "https://bettervolunteer.org/he/"
    assert head.alternates()["en"] == "https://bettervolunteer.org/en/"
    assert head.meta["og:image"] == "https://bettervolunteer.org/static/core/img/og-card.png"


def test_a_page_in_a_language_that_is_not_live_says_noindex_and_offers_no_versions(client):
    response = client.get("/fr/")
    assert response.status_code == 200  # reachable by its address (docs/LAUNCH.md D3)
    assert response["X-Robots-Tag"] == "noindex"
    head = Head(response.content.decode())
    assert head.meta["robots"] == "noindex"
    assert head.link("canonical") is None and not head.alternates()
    assert head.meta["og:title"]  # a shared link still has its preview
    live = client.get("/en/")
    assert "X-Robots-Tag" not in live and Head(live.content.decode()).meta.get("robots") is None
    # the menu in the body may list a draft (test_language_menu.py); the tags search engines read never do
    tags = live.content.decode().split("</head>")[0]
    for code, _name in settings.LANGUAGES:
        assert languages.is_live(code) == (f"/{code}/" in tags)


def test_a_page_that_is_not_there_carries_no_canonical_link_language_versions_or_preview(client):
    response = client.get("/en/no-such-page/")
    assert response.status_code == 404
    head = Head(response.content.decode())
    assert head.link("canonical") is None and head.alternates() == {}
    assert not [key for key in head.meta if key.startswith(("og:", "twitter:"))]


def test_a_public_profile_keeps_its_own_preview_and_a_private_one_has_none(client, volunteer):
    url = f"/en/u/{profiles.profile_for(volunteer).handle}/"
    profiles.set_visibility(volunteer, "public")
    head = head_of(client, url)
    assert head.counts["og:title"] == 1 and head.meta["og:type"] == "profile"
    assert head.meta["twitter:card"] == "summary" and head.meta["robots"] == "noindex, nofollow"
    assert head.link("canonical") == "http://testserver" + url
    profiles.set_visibility(volunteer, "private")
    assert client.get(url).status_code == 404


def test_the_preview_image_is_1200_by_630_and_small_enough_for_messaging_apps():
    data = PREVIEW.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (seo.IMAGE_WIDTH, seo.IMAGE_HEIGHT) == (1200, 630)
    assert len(data) < 300_000


def test_the_live_languages_come_from_one_function_in_the_menu_order():
    assert languages.live_languages() == ("en", "he")
    assert seo.hreflang("pt-br") == "pt-BR" and seo.hreflang("zh-hans") == "zh-Hans"


def test_capture_keeps_a_block_as_one_line_of_text_escaped_once_for_reuse():
    template = Template(
        '{% load capture %}{% capture as t %}  A "quoted" <b>bold</b> &amp; Q&A\n {{ x }}  {% endcapture %}[{{ t }}][{{ t }}]'
    )
    one = "A &quot;quoted&quot; bold &amp; Q&amp;A &lt;i&gt;"  # a quote cannot end an attribute, markup is gone, text is escaped once
    assert template.render(Context({"x": "<i>"})) == f"[{one}][{one}]"
    with pytest.raises(TemplateSyntaxError):
        Template("{% load capture %}{% capture t %}x{% endcapture %}")


def test_a_translation_with_a_double_quote_stays_inside_its_attribute(client):
    head = head_of(client, "/he/waitlist/")  # its Hebrew sentence quotes the brand name
    assert head.meta["description"].startswith('"עדיף להתנדב" נפתחת ב')
    assert (
        head.meta["og:description"] == head.meta["twitter:description"] == head.meta["description"]
    )
    assert head.meta["og:site_name"] == "עדיף להתנדב" and head.meta["og:image:alt"]
