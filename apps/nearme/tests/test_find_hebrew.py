"""The Hebrew Find page keeps no English filter label, and the languages it lists are named in the language of the page."""

import re

import pytest
from django.utils import translation

from apps.nearme.find import options

LATIN = re.compile(r"[A-Za-z]{3,}")
ALLOWED = {"GeoNames"}  # the attribution names its source


def words_of(html):
    body = html.split("<body", 1)[1].split(">", 1)[1]  # after the body tag's own attributes
    body = re.sub(r"<(script|svg|style)\b.*?</\1>", " ", body, flags=re.S)
    # the menu names each language in itself, so its links are not counted
    body = re.sub(r"<a [^>]*hreflang=.*?</a>", " ", body, flags=re.S)
    # the footer's version line ends in the release, ten hex digits: a build identifier, not a word, and a run of
    # three letters in it (for example "aace") is a matter of which files shipped
    body = re.sub(r'(<p class="footer-version">[^<]*?)[0-9a-f]{10}', r"\1", body)
    return LATIN.findall(re.sub(r"<[^>]+>", " ", body))


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/he/find/", "/he/find/?tab=nonprofits"])
def test_the_hebrew_find_page_holds_no_english_word(client, path):
    left = [word for word in words_of(client.get(path).content.decode()) if word not in ALLOWED]
    assert left == []


def test_the_languages_are_named_in_the_page_language():
    with translation.override("en"):
        english = {code: str(name) for code, name in options.languages()}
    with translation.override("he"):
        hebrew = {code: str(name) for code, name in options.languages()}
    assert english["ar"] == "Arabic" and english["en"] == "English"
    assert all(re.search(r"[֐-׿]", name) for name in hebrew.values())
