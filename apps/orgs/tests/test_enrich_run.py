"""R3 running the sources: what is stored, what is never overwritten, the robots rules and the hourly cap (every outside call is replaced)."""

import pytest
from PIL import Image

from apps.external import netguard
from apps.media import services as media
from apps.orgs.enrich import run, show, site, sources
from apps.orgs.models import Enrichment

from .test_enrich_parts import HOME, picture

pytestmark = pytest.mark.django_db
EIN = "990000001"
BASE = {
    "address": "12 MAIN STREET, AUSTIN, TX, 78701",
    "revenue": 900,
    "programs": ["Human services"],
}
IRS = {
    "mission": "WE FEED PEOPLE.",
    "website": "www.example.org",
    "phone": "5125550123",
    "programs": ["Food pantry"],
}


@pytest.fixture
def us_sources(monkeypatch):
    monkeypatch.setattr(sources, "propublica", lambda ein, timeout=4: dict(BASE))


def test_the_sources_are_merged_into_one_row(us_sources):
    row = run.enrich("US", EIN, "Example Food Bank", irs=IRS)
    assert (row.country, row.identifier, row.state) == ("US", EIN, "ok")
    assert row.mission == "We feed people." and row.phone == "(512) 555-0123"
    assert row.website == "https://www.example.org/" and row.programs == ["Food pantry"]
    assert row.sources == "irs990,propublica" and row.revenue == 900


def test_a_source_that_does_not_answer_writes_nothing(monkeypatch):
    monkeypatch.setattr(sources, "propublica", lambda ein, timeout=4: None)
    assert run.enrich("US", EIN) is None and not Enrichment.objects.exists()


def test_an_empty_answer_is_remembered_and_asked_again_only_after_the_retry_days(
    monkeypatch, switches
):
    switches(retry_days=30)
    monkeypatch.setattr(sources, "propublica", lambda ein, timeout=4: {})
    row = run.enrich("US", EIN)
    assert row.state == "empty" and not run.due(row)
    Enrichment.objects.update(fetched_at=row.fetched_at.replace(year=2020))
    assert run.due(Enrichment.objects.get())


def test_an_edited_or_hidden_row_is_never_overwritten(us_sources):
    row = run.enrich("US", EIN, irs=IRS)
    row.mission = "Our own words."
    row.save()
    assert (
        run.enrich("US", EIN, irs={"mission": "OTHER", "phone": "5125559999"}).mission
        == "Our own words."
    )
    Enrichment.objects.update(hidden=True, phone="")
    assert run.enrich("US", EIN, irs=IRS).phone == ""


def test_israel_uses_the_amuta_source_and_other_countries_none(monkeypatch):
    monkeypatch.setattr(
        sources, "amuta", lambda n, timeout=4: {"mission": "לסייע", "address": "הרצל 1, חיפה"}
    )
    assert run.enrich("IL", "589990019").mission == "לסייע"
    assert run.enrich("other", "1") is None


def fake_web(monkeypatch, files):
    """Replace the guarded fetch: `files` maps an address to (status, body)."""

    def get(url, **kwargs):
        status, body = files.get(url, (404, b""))
        return url, status, body

    monkeypatch.setattr(netguard, "get", get)


def test_the_front_page_and_both_pictures_are_copied_and_labelled(
    monkeypatch, switches, us_sources
):
    switches(website_images=True)
    fake_web(monkeypatch, {
        "https://www.example.org/robots.txt": (404, b""),
        "https://www.example.org/": (200, HOME.encode()),
        "https://www.example.org/cover.jpg": (200, picture((1400, 700))),
        "https://www.example.org/touch.png": (200, picture((300, 300))),
    })  # fmt: skip
    row = run.enrich("US", EIN, site=True, irs=IRS)
    assert (
        row.images_from == "www.example.org"
        and row.logo
        and row.cover
        and row.email == "hello@example.org"
    )
    assert max(Image.open(media.open(row.cover)).size) <= 1280
    assert "website" in row.sources


def test_robots_txt_that_forbids_us_stops_the_visit(monkeypatch, switches, us_sources):
    switches(website_images=True)
    fake_web(monkeypatch, {
        "https://www.example.org/robots.txt": (200, b"User-agent: BetterVolunteerBot\nDisallow: /\n"),
        "https://www.example.org/": (200, HOME.encode()),
    })  # fmt: skip
    row = run.enrich("US", EIN, site=True, irs=IRS)
    assert not row.logo_id and not row.cover_id and row.email == "" and "website" not in row.sources


def test_a_server_error_or_a_forbidden_robots_file_is_read_as_keep_out(monkeypatch):
    for status in (403, 500):
        fake_web(monkeypatch, {"https://www.example.org/robots.txt": (status, b"")})
        assert site.Visit().allowed("https://www.example.org/") is False


def test_the_website_visit_is_off_unless_its_switch_is_on(monkeypatch, switches, us_sources):
    switches(website_images=False)
    fake_web(monkeypatch, {"https://www.example.org/": (200, HOME.encode())})
    assert run.enrich("US", EIN, site=True, irs=IRS).email == ""


def test_a_wrong_sized_or_wrong_type_picture_is_skipped(monkeypatch, switches, us_sources):
    switches(website_images=True)
    fake_web(monkeypatch, {
        "https://www.example.org/robots.txt": (404, b""),
        "https://www.example.org/": (200, HOME.encode()),
        "https://www.example.org/cover.jpg": (200, picture((300, 200))),  # too small for a cover
        "https://www.example.org/touch.png": (200, b"<svg/>"),  # not a JPEG, PNG or WebP
    })  # fmt: skip
    row = run.enrich("US", EIN, site=True, irs=IRS)
    assert not row.logo_id and not row.cover_id and row.images_from == ""


def test_the_owners_removal_means_the_pictures_are_not_fetched_again(
    monkeypatch, switches, us_sources
):
    switches(website_images=True)
    fake_web(monkeypatch, {
        "https://www.example.org/robots.txt": (404, b""),
        "https://www.example.org/": (200, HOME.encode()),
        "https://www.example.org/cover.jpg": (200, picture()),
    })  # fmt: skip
    run.enrich("US", EIN, irs=IRS)
    Enrichment.objects.update(images_from=run.KEPT)
    assert not run.enrich("US", EIN, site=True, irs=IRS).cover_id


def test_first_open_asks_at_most_open_per_hour_times(monkeypatch, switches):
    switches(fetch_on_open=True, open_per_hour=3)
    answers = [run.allow_open_fetch() for _ in range(5)]
    assert answers == [True, True, True, False, False]


def test_first_open_asks_the_sources_once_and_never_fails_the_page(
    monkeypatch, switches, us_sources
):
    switches(fetch_on_open=True, show=True)
    assert show.row_for("US", EIN, open_fetch=True, name="X").address
    monkeypatch.setattr(run, "enrich", lambda *a, **k: 1 / 0)
    Enrichment.objects.all().delete()
    assert show.row_for("US", EIN, open_fetch=True) is None


def test_a_later_batch_replaces_a_lone_category_line_with_real_program_names(monkeypatch):
    monkeypatch.setattr(sources, "propublica", lambda ein, timeout=4: dict(BASE))
    row = run.enrich("US", EIN, "Example Food Bank")
    assert row.programs == ["Human services"]
    row = run.enrich("US", EIN, "Example Food Bank", irs=IRS)
    assert row.programs == ["Food pantry"]
    assert show.field_of_work(row, row.programs) is False


def test_a_category_line_is_kept_when_the_batch_gives_no_real_program(monkeypatch):
    monkeypatch.setattr(sources, "propublica", lambda ein, timeout=4: dict(BASE))
    run.enrich("US", EIN, "Example Food Bank")
    row = run.enrich("US", EIN, "Example Food Bank", irs={"programs": ["Human services"]})
    assert row.programs == ["Human services"]


def test_real_program_lines_are_never_replaced(monkeypatch):
    monkeypatch.setattr(sources, "propublica", lambda ein, timeout=4: dict(BASE))
    run.enrich("US", EIN, "Example Food Bank", irs=IRS)
    row = run.enrich("US", EIN, "Example Food Bank", irs={"programs": ["Other work"]})
    assert row.programs == ["Food pantry"]
