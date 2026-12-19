"""The installable app (slice F1): the release is derived from the shipped files, /sw.js carries it, an old install's addresses still answer, the offline page is the same for everyone and the offline card is private to the member and off when the switch is."""

import json
import re

import pytest
from django.conf import settings
from django.urls import reverse

from apps.core import installable, release
from apps.events import services as events
from apps.events.tests.conftest import make_day

CODES = [code for code, _name in settings.LANGUAGES]


@pytest.fixture
def card_on(monkeypatch):
    monkeypatch.setattr(installable, "card_enabled", lambda: True)


@pytest.fixture
def card_off(monkeypatch):
    monkeypatch.setattr(installable, "card_enabled", lambda: False)


def test_the_version_is_ten_hex_characters_and_the_same_every_time():
    assert re.fullmatch(r"[0-9a-f]{10}", release.version())
    assert release.version() == release.version()


def test_any_shipped_file_changing_changes_the_version():
    files = {"a/static/x.css": b"1", "a/templates/y.html": b"2"}
    base = release.digest(files, files.__getitem__)
    assert release.digest(files, lambda rel: files[rel] + b"!") != base
    assert release.digest([*files, "a/static/new.js"], lambda rel: files.get(rel, b"")) != base
    assert release.digest(list(files)[:1], files.__getitem__) != base
    assert release.digest(list(reversed(files)), files.__getitem__) == base


def test_the_shipped_set_covers_templates_static_catalogues_and_the_worker():
    shipped = release.shipped_files()
    assert "apps/core/sw.js" in shipped
    assert "apps/core/templates/core/base.html" in shipped
    assert "apps/core/static/core/app.js" in shipped
    assert any(rel.endswith("django.po") for rel in shipped)
    assert any(rel.startswith("static/css/") for rel in shipped)
    assert not any(rel.endswith(".mo") or "__pycache__" in rel for rel in shipped)


def test_the_release_guard_passes_on_this_repository():
    from apps.core.tests.scripts_loader import load

    check = load("check_release")
    assert check.check_release([], lambda rel: (check.ROOT / rel).read_text("utf-8")) == []
    assert check.ships("apps/newapp/static/newapp/x.js")
    assert check.ships("apps/newapp/templates/newapp/x.html")
    assert not check.ships("apps/newapp/views.py")


def test_the_worker_source_names_this_release_and_keeps_the_offline_files(client):
    response = client.get("/sw.js")
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/javascript")
    assert "no-cache" in response["Cache-Control"]
    assert response["Service-Worker-Allowed"] == "/"
    body = response.content.decode()
    assert f'const RELEASE = "{release.version()}"' in body
    assert "__RELEASE__" not in body and "__PRECACHE__" not in body
    listed = json.loads(re.search(r"const PRECACHE = (\[.*?\]);", body, re.S).group(1))
    for code in CODES:
        assert f"/{code}/offline/" in listed
    assert any(url.endswith("offline.js") for url in listed)


def test_the_worker_never_installs_itself_and_never_caches_a_page_it_got_from_the_network():
    source = (release.BASE / "apps/core/sw.js").read_text(encoding="utf-8")
    assert source.count("skipWaiting") == 1
    assert source.index("skipWaiting") > source.index('addEventListener("message"')
    assert "cache.put" not in source and "addAll" not in source and "cache.add(" in source


def test_version_json_gives_the_release_and_is_never_cached(client):
    response = client.get("/version.json")
    assert response.json() == {"release": release.version()}
    assert "no-cache" in response["Cache-Control"]


@pytest.mark.parametrize("address", release.PAST_ADDRESSES)
def test_every_address_a_saved_copy_used_still_answers(client, address):
    response = client.get(address, follow=True)
    assert response.status_code == 200


def test_the_manifest_keeps_the_identity_of_old_installs_and_adds_a_maskable_icon(client):
    data = client.get("/manifest.webmanifest").json()
    assert data["id"] == "/" and data["start_url"] == "/" and data["scope"] == "/"
    assert any(icon.get("purpose") == "maskable" for icon in data["icons"])


@pytest.mark.parametrize("code", CODES)
def test_the_offline_page_exists_in_every_language_and_is_the_same_for_everyone(
    client, volunteer, code
):
    url = reverse("core:offline") if code == "en" else f"/{code}/offline/"
    first = client.get(url)
    assert first.status_code == 200 and "noindex" in first["X-Robots-Tag"]
    html = first.content.decode()
    assert f'lang="{code}"' in html and "csrf" not in html.lower()
    client.force_login(volunteer)
    assert client.get(url).content == first.content


def test_the_card_is_refused_to_a_visitor_and_never_stored_by_anything_between(client, card_on):
    response = client.get(reverse("core:card"))
    assert response.status_code == 403 and response.json()["card"] is None
    assert response["Cache-Control"] == "private, no-store" and response["Vary"] == "Cookie"


def test_the_card_is_the_members_next_day_and_nothing_of_anyone_elses(
    client, volunteer, stranger, org, card_on
):
    day = make_day(org)
    events.join(volunteer, day)
    client.force_login(volunteer)
    card = client.get(reverse("core:card")).json()["card"]
    assert card["title"] == "Pantry shift" and card["org"] == org.name
    assert "1 Main Street" in card["address"] and card["url"] == day.get_absolute_url()
    client.force_login(stranger)
    assert client.get(reverse("core:card")).json()["card"] is None


def test_a_private_site_address_shows_only_where_the_days_page_shows_it(
    client, volunteer, org, card_on
):
    day = make_day(org, private_site=True)
    events.join(volunteer, day)
    client.force_login(volunteer)
    assert "1 Main Street" in client.get(reverse("core:card")).json()["card"]["address"]


def test_an_online_day_has_no_address_on_the_card(client, volunteer, org, card_on):
    events.join(volunteer, make_day(org, remote=True))
    client.force_login(volunteer)
    assert client.get(reverse("core:card")).json()["card"]["address"] == ""


def test_with_the_switch_off_nothing_is_fetched_or_kept(client, volunteer, org, card_off):
    events.join(volunteer, make_day(org))
    client.force_login(volunteer)
    assert client.get(reverse("core:card")).status_code == 403
    html = client.get("/en/", follow=True).content.decode()
    assert 'data-card-member=""' in html and 'data-card-url=""' in html


def test_the_page_names_the_members_cache_with_an_opaque_key_and_a_visitor_has_none(
    client, volunteer, card_on
):
    visitor = client.get("/en/").content.decode()
    assert 'data-card-member=""' in visitor
    client.force_login(volunteer)
    html = client.get("/en/", follow=True).content.decode()
    key = re.search(r'data-card-member="([0-9a-f]{16})"', html).group(1)
    assert key == installable.member_key(volunteer)
    assert str(volunteer.pk) != key and str(volunteer.email) not in key
    assert 'data-card-url="/en/app/card/"' in html


def test_every_page_shows_the_version_and_the_update_button_and_loads_the_app_script(client):
    html = client.get("/en/").content.decode()
    assert f"Version {release.version()}" in html
    assert 'id="update-banner"' in html and "hidden" in html
    assert re.search(r'<script src="/static/core/app[^"]*\.js" defer>', html)
    assert f'data-release="{release.version()}"' in html


def test_the_card_switch_is_off_in_the_data_file_and_the_page_script_has_no_inline_code():
    assert (
        json.loads((release.BASE / "data/app.json").read_text("utf-8"))["offline_card_enabled"]
        is False
    )
    html = (release.BASE / "apps/core/templates/core/_update.html").read_text("utf-8")
    assert "<script" not in html and "onclick" not in html


def test_the_only_script_every_page_adds_is_the_external_app_file(client):
    html = client.get("/en/").content.decode()
    tags = re.findall(r"<script[^>]*>", html)
    assert tags and all(" src=" in tag for tag in tags)  # strict CSP: no inline script
    assert "<script>" not in html


@pytest.mark.django_db
@pytest.mark.parametrize("country", ["", "US", "IL"])
def test_every_precached_page_answers_directly_in_every_instance(client, settings, country):
    settings.BV_COUNTRY = country
    # the offline pages must answer directly (a 404 or redirect there fails the install, so no copy would ever update).
    pages = [a for a in installable.precache() if not a.startswith("/static/")]
    assert len(pages) == len(settings.LANGUAGES)
    for address in pages:
        response = client.get(address)
        assert response.status_code == 200, (country, address, response.status_code)


def test_every_precached_file_exists_in_the_static_folders():
    from django.contrib.staticfiles import finders  # noqa: PLC0415

    for name in installable.ASSETS:
        assert finders.find(name), name
