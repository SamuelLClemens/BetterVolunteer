"""R3 pages: what visitors see, who may fetch a picture, owner controls, indexing, and strict country separation (M1)."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.media import services as media
from apps.orgs.enrich import run
from apps.orgs.models import Enrichment, RegistryClaim

from .test_enrich_parts import picture

pytestmark = pytest.mark.django_db
US, IL = "990000001", "589990019"
FIELDS = {"mission": "We feed people.", "address": "12 Main Street, Austin, TX 78701", "phone": "(512) 555-0123",
          "email": "hello@example.org", "website": "https://www.example.org/", "programs": ["Food pantry"]}  # fmt: skip


def row(country="US", identifier=US, **extra):
    return Enrichment.objects.create(
        country=country,
        identifier=identifier,
        fetched_at=timezone.now(),
        sources="irs990",
        **(FIELDS | extra),
    )


def listed(client, country="US", number=US, **headers):
    return client.get(reverse("orgs:listed", args=[country, number]), **headers)


def test_nothing_imported_shows_while_the_switch_is_off(client, us_registry, switches):
    switches(show=False)
    row()
    assert b"We feed people." not in listed(client).content


def test_an_unclaimed_page_shows_the_imported_details(client, us_registry, switches):
    switches(show=True)
    row()
    html = listed(client).content.decode()
    for text in (
        "We feed people.",
        "(512) 555-0123",
        "hello@example.org",
        "12 Main Street",
        "Food pantry",
        "public sources",
    ):
        assert text in html
    assert 'rel="nofollow ugc noopener noreferrer"' in html


def test_the_pictures_are_labelled_with_their_website_and_served_to_anyone(
    client, us_registry, switches
):
    switches(show=True)
    logo = media.accept_import(picture(), "org_logo", 256)
    cover = media.accept_import(picture(), "org_cover", 800)
    row(logo=logo, cover=cover, images_from="www.example.org")
    html = listed(client).content.decode()
    assert "taken from www.example.org" in html and f"/images/{cover.key}/" in html
    assert client.get(f"/images/{cover.key}/").status_code == 200  # an anonymous visitor
    Enrichment.objects.update(hidden=True)
    assert (
        client.get(f"/images/{cover.key}/").status_code == 404
        and "taken from" not in listed(client).content.decode()
    )


def test_a_picture_nobody_shows_is_not_served(client, db, switches):
    switches(show=True)
    stray = media.accept_import(picture(), "org_cover", 800)
    assert client.get(f"/images/{stray.key}/").status_code == 404


def test_an_unclaimed_page_is_indexable_only_with_real_content_and_its_switch(
    client, us_registry, switches
):
    switches(show=True, index_unclaimed=True)
    assert listed(client).headers["X-Robots-Tag"] == "noindex, nofollow"  # no row yet
    row(mission="")
    assert "X-Robots-Tag" in listed(client).headers  # no mission: still not real content
    Enrichment.objects.update(mission="We feed people.")
    response = listed(client)
    assert (
        "X-Robots-Tag" not in response.headers
        and 'content="noindex' not in response.content.decode()
    )
    switches(show=True, index_unclaimed=False)
    assert listed(client).headers["X-Robots-Tag"] == "noindex, nofollow"


def test_the_first_open_fills_the_page_when_its_switch_is_on(
    client, us_registry, switches, monkeypatch
):
    from apps.orgs.enrich import sources  # noqa: PLC0415

    switches(show=True, fetch_on_open=True)
    monkeypatch.setattr(
        sources,
        "propublica",
        lambda ein, timeout=4: {
            "address": "1 MAIN STREET, AUSTIN, TX",
            "programs": ["Human services"],
        },
    )
    assert "1 Main Street" in listed(client).content.decode()
    assert Enrichment.objects.filter(identifier=US).count() == 1


@pytest.fixture
def claimed(org):
    RegistryClaim.objects.create(org=org, country="US", identifier=US, state="matched")
    return org


def test_a_claimed_page_puts_the_owners_words_first(client, claimed, switches):
    switches(show=True)
    row(mission="Imported mission.", website="https://imported.example/")
    claimed.website = "https://own.example/"
    claimed.save()
    html = client.get(claimed.get_absolute_url()).content.decode()
    assert (
        "We run a shelter." in html and "Imported mission." not in html
    )  # the owner's description wins
    assert (
        "https://imported.example/" not in html and "(512) 555-0123" in html
    )  # only blanks are filled


def test_the_owner_replaces_a_picture_and_the_copy_is_removed(
    client, claimed, owner, switches, django_capture_on_commit_callbacks
):
    switches(show=True)
    copied = media.accept_import(picture(), "org_cover", 800)
    row(cover=copied, images_from="www.example.org")
    client.force_login(owner)
    own = SimpleUploadedFile("cover.jpg", picture((1600, 800)), content_type="image/jpeg")
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            reverse("orgs:imported", args=[claimed.slug]), {"action": "cover", "cover": own}
        )
    assert response.status_code == 302
    fresh = Enrichment.objects.get()
    assert fresh.cover_id != copied.pk and fresh.cover.owner == owner
    copied.refresh_from_db()
    assert copied.removed is not None and copied.key == ""
    assert "taken from" not in client.get(claimed.get_absolute_url()).content.decode()


def test_the_owner_removes_the_copied_pictures_and_they_stay_away(client, claimed, owner, switches):
    switches(show=True)
    row(cover=media.accept_import(picture(), "org_cover", 800), images_from="www.example.org")
    client.force_login(owner)
    client.post(reverse("orgs:imported", args=[claimed.slug]), {"action": "remove_images"})
    fresh = Enrichment.objects.get()
    assert fresh.cover_id is None and fresh.images_from == run.KEPT


def test_the_owner_can_withdraw_everything_and_bring_it_back(client, claimed, owner, switches):
    switches(show=True)
    row()
    client.force_login(owner)
    url = reverse("orgs:imported", args=[claimed.slug])
    client.post(url, {"action": "hide"})
    assert "(512) 555-0123" not in client.get(claimed.get_absolute_url()).content.decode()
    client.post(url, {"action": "show"})
    assert "(512) 555-0123" in client.get(claimed.get_absolute_url()).content.decode()


def test_only_owners_and_admins_of_a_matched_nonprofit_reach_the_controls(
    client, claimed, coordinator, stranger, org
):
    url = reverse("orgs:imported", args=[claimed.slug])
    assert client.get(url).status_code == 302  # signed out: sent to log in
    client.force_login(stranger)
    assert client.get(url).status_code == 404  # not on the team: the page does not exist
    client.force_login(coordinator)
    assert client.get(url).status_code == 200
    assert (
        client.post(url, {"action": "hide"}).status_code == 403
    )  # a coordinator may look, not change
    assert not Enrichment.objects.exists()


def test_a_nonprofit_the_register_did_not_match_has_no_controls(client, org, owner):
    client.force_login(owner)
    assert client.get(reverse("orgs:imported", args=[org.slug])).status_code == 404


def test_a_bad_upload_is_refused_with_a_message_and_changes_nothing(client, claimed, owner):
    client.force_login(owner)
    bad = SimpleUploadedFile("x.jpg", b"<svg onload=alert(1)>", content_type="image/jpeg")
    response = client.post(
        reverse("orgs:imported", args=[claimed.slug]), {"action": "logo", "logo": bad}, follow=True
    )
    assert (
        response.status_code == 200 and not Enrichment.objects.filter(logo__isnull=False).exists()
    )


# --- M1: one country at a time -------------------------------------------------------------------


def test_the_same_digits_in_two_countries_never_share_a_row(
    client, us_registry, il_registry, switches
):
    switches(show=True)
    row("US", "589990019", mission="United States text.")
    row("IL", IL, mission="טקסט ישראלי")
    assert b"\xd7\x98\xd7\xa7\xd7\xa1\xd7\x98" in listed(client, "IL", IL).content
    assert b"United States text." not in listed(client, "IL", IL).content
    assert "טקסט ישראלי" not in listed(client, "US", US).content.decode()


def test_a_first_open_in_one_country_asks_only_that_countrys_source(
    client, il_registry, switches, monkeypatch
):
    from apps.orgs.enrich import sources  # noqa: PLC0415

    switches(show=True, fetch_on_open=True)
    asked = []
    monkeypatch.setattr(sources, "propublica", lambda *a, **k: asked.append("US") or {})
    monkeypatch.setattr(
        sources, "amuta", lambda *a, **k: asked.append("IL") or {"mission": "לסייע"}
    )
    listed(client, "IL", IL)
    assert asked == ["IL"]


def test_the_batch_takes_one_country_and_one_city_and_writes_only_that(
    il_registry, us_registry, monkeypatch, capsys
):
    from django.core.management import call_command  # noqa: PLC0415

    from apps.orgs.enrich import sources  # noqa: PLC0415
    from apps.orgs.management.commands import enrich_orgs  # noqa: PLC0415

    monkeypatch.setattr(
        enrich_orgs, "_il_order", lambda city: [IL, US]
    )  # a stray US number in the IL list
    monkeypatch.setattr(sources, "amuta", lambda n, timeout=4: {"mission": "לסייע"})
    call_command("enrich_orgs", "IL", "--city", "חיפה", "--limit", "5")
    assert list(Enrichment.objects.values_list("country", "identifier")) == [("IL", IL)]
    capsys.readouterr()


def test_a_batch_is_capped_and_never_the_whole_register(il_registry, monkeypatch):
    from django.core.management import call_command  # noqa: PLC0415

    from apps.orgs.management.commands import enrich_orgs  # noqa: PLC0415

    seen = []
    monkeypatch.setattr(enrich_orgs, "_il_order", lambda city: [IL])
    monkeypatch.setattr(run, "enrich", lambda *a, **k: seen.append(a) or None)
    call_command("enrich_orgs", "IL", "--city", "חיפה", "--limit", "999999")
    assert len(seen) == 1 and enrich_orgs.MAX_LIMIT == 500


def test_the_edit_page_links_to_the_controls_only_for_a_matched_nonprofit(client, claimed, owner):
    client.force_login(owner)
    assert (
        reverse("orgs:imported", args=[claimed.slug])
        in client.get(reverse("orgs:edit", args=[claimed.slug])).content.decode()
    )
    RegistryClaim.objects.all().delete()
    assert (
        reverse("orgs:imported", args=[claimed.slug])
        not in client.get(reverse("orgs:edit", args=[claimed.slug])).content.decode()
    )
