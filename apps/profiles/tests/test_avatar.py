"""The avatar builder (AV1): only names in the manifest are accepted, the sanitiser keeps plain shapes, every shipped part is clean and in the LICENSE, an empty avatar draws nothing, and the drawing shows on the profile and on member home."""

import json

import pytest
from django.test import Client
from django.urls import reverse

from apps.profiles import avatar, avatarsvg, look, services

FIVE = {
    "skin": "tone-3",
    "hair": "peeps-afro",
    "face": "peeps-calm",
    "accessories": "none",
    "background": "sky",
}


@pytest.fixture
def vera_client(volunteer):
    client = Client()
    client.force_login(volunteer)
    return client


def test_five_valid_names_are_accepted():
    assert avatar.clean(FIVE) == FIVE
    assert avatar.is_set(FIVE)


@pytest.mark.parametrize(
    "key,value",
    [
        ("hair", "../../../etc/passwd"),
        ("hair", "face/peeps-calm"),
        ("hair", "peeps-calm"),  # a name of another list
        ("face", "peeps-afro"),
        ("skin", "#ffffff"),
        ("background", "<script>"),
        ("accessories", ""),
        ("hair", ["peeps-afro"]),
        ("hair", None),
    ],
)
def test_a_name_outside_the_manifest_refuses_the_whole_choice(key, value):
    assert avatar.clean({**FIVE, key: value}) is None
    assert avatar.render({**FIVE, key: value}) == ""


def test_a_missing_key_or_a_non_mapping_is_refused():
    assert avatar.clean({k: v for k, v in FIVE.items() if k != "hair"}) is None
    assert avatar.clean("hair") is None
    assert avatar.clean(None) is None


def test_an_empty_avatar_draws_nothing(volunteer):
    profile = services.profile_for(volunteer)
    assert profile.avatar == {}
    assert avatar.render(profile.avatar) == ""
    assert not avatar.is_set(profile.avatar)
    assert avatar.labels({}) == {}


def test_a_rendered_avatar_is_one_svg_with_no_script_or_link():
    svg = avatar.render(FIVE)
    assert svg.startswith("<svg") and svg.endswith("</svg>")
    for banned in (
        "<script",
        "onload",
        "href",
        "url(",
        "foreignObject",
        "{skin}",
        "{ink}",
        "{clothing}",
    ):
        assert banned not in svg
    assert 'class="av-bg av-bg-sky"' in svg


def test_the_sanitiser_drops_everything_but_plain_shapes():
    dirty = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9" onload="x()">'
        "<script>alert(1)</script><foreignObject><p>hi</p></foreignObject><style>@import url(http://e.example/a.css)</style>"
        '<image href="http://e.example/a.png"/><use href="#a"/>'
        '<path d="M0 0L9 9" onclick="x()" fill="url(#g)" stroke="red" style="fill:red"/>'
        '<g fill="@import x"><circle cx="1" cy="1" r="1" fill="javascript:x"/></g></svg>'
    )
    clean = avatarsvg.sanitise(dirty, "0 0 9 9")
    for banned in (
        "script",
        "foreignObject",
        "style",
        "image",
        "use",
        "onclick",
        "onload",
        "url(",
        "@import",
        "javascript",
        "e.example",
        "alert",
    ):
        assert banned not in clean
    assert 'd="M0 0L9 9"' in clean and 'stroke="red"' in clean
    assert avatarsvg.is_clean(clean)
    assert not avatarsvg.is_clean(dirty)


def test_the_sanitiser_refuses_what_is_not_svg():
    with pytest.raises(ValueError):
        avatarsvg.sanitise("<html><body/></html>", "0 0 9 9")
    with pytest.raises(ValueError):
        avatarsvg.sanitise("not xml", "0 0 9 9")


def test_every_shipped_part_is_clean_and_listed_once():
    data = avatar.manifest()
    files = [avatar.DIR / "base.svg"]
    for layer, rows in data["parts"].items():
        ids = [row["id"] for row in rows]
        assert len(ids) == len(set(ids))
        for row in rows:
            assert "/" not in row["id"] and ".." not in row["id"]
            if row["id"] != "none":
                files.append(avatar.DIR / layer / f"{row['id']}.svg")
    for path in files:
        assert path.is_file(), path
        assert avatarsvg.is_clean(path.read_text(encoding="utf-8")), path
    on_disk = {p for p in avatar.DIR.rglob("*.svg")}
    assert on_disk == set(files)


def test_every_style_and_part_is_in_the_licence_file():
    text = (avatar.DIR / "LICENSE").read_text(encoding="utf-8")
    data = avatar.manifest()
    assert set(data["styles"]) == {"peeps", "lorelei", "notionists"}
    for style in data["styles"].values():
        for field in ("title", "designer", "licence", "source", "package", "licence_url"):
            assert style[field] in text
        assert style["licence"] == "CC0 1.0"
    assert data["retrieved"] in text
    for layer, rows in data["parts"].items():
        for row in rows:
            assert row["style"] in data["styles"] or row["id"] == "none"
            if row["id"] != "none":
                assert f"{layer}/{row['id']}.svg" in text


def test_the_manifest_is_valid_json_with_the_five_lists():
    data = json.loads((avatar.DIR / "parts.json").read_text(encoding="utf-8"))
    assert set(avatar.options()) == set(avatar.KEYS)
    assert all(avatar.options()[key] for key in avatar.KEYS)
    assert data["viewBox"] == "0 0 704 704"


def test_the_builder_saves_five_choices_and_refuses_a_bad_one(volunteer, vera_client):
    assert vera_client.get(reverse("profiles:avatar")).status_code == 200
    bad = vera_client.post(reverse("profiles:avatar_save"), {**FIVE, "hair": "../x"})
    assert bad.status_code == 302
    assert services.profile_for(volunteer).avatar == {}
    ok = vera_client.post(reverse("profiles:avatar_save"), FIVE)
    assert ok.status_code == 302
    assert services.profile_for(volunteer).avatar == FIVE
    page = vera_client.get(reverse("profiles:avatar"))
    assert b"avatar-art" in page.content and page["X-Robots-Tag"] == "noindex, nofollow"


def test_the_builder_needs_a_signed_in_member():
    anon = Client()
    assert anon.get(reverse("profiles:avatar")).status_code == 302
    assert anon.post(reverse("profiles:avatar_save"), FIVE).status_code == 302


def test_the_avatar_shows_on_the_profile_and_on_home(volunteer, vera_client):
    look.set_built(volunteer, FIVE)
    assert b"avatar-art" in vera_client.get(reverse("profiles:me")).content
    assert b"avatar-art" in vera_client.get(reverse("home:index")).content


def test_without_an_avatar_neither_page_draws_one(vera_client):
    assert b"avatar-art" not in vera_client.get(reverse("profiles:me")).content
    assert b"avatar-art" not in vera_client.get(reverse("home:index")).content


def test_the_choices_are_in_the_data_download(volunteer):
    look.set_built(volunteer, FIVE)
    assert look.export(volunteer)["avatar"] == FIVE
