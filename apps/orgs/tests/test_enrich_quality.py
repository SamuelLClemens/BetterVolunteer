"""R3 quality (2026-11-11 trial): a stock Israeli goal is neither stored nor shown nor counted as content, and a United States batch is ordered by real revenue."""

import pytest
from django.core.management import call_command

from apps.orgs.enrich import clean, ranking, run, show, sources
from apps.orgs.models import Enrichment
from apps.orgs.tests.test_enrich_pages import row

from .conftest import EIN_OTHER

pytestmark = pytest.mark.django_db
STOCK = "לעסוק בסוגי עיסוק שפורטו בתקנון"
GENUINE = "לקיים, להרחיב ולשפר את בית החולים, ולספק שירותי רפואה."


@pytest.mark.parametrize(
    "value",
    [STOCK, STOCK + ".", " " + STOCK + " ", "To engage in occupations listed in the articles"],
)
def test_a_stock_goal_is_empty_and_a_genuine_one_is_kept(value):
    assert clean.mission(value, 1000) == ""
    assert clean.mission(GENUINE, 1000) == GENUINE
    assert clean.mission("לעסוק בסוגי עיסוק שפורטו בתקנון ולקיים מרכז רפואי לילדים בירושלים", 1000) != ""  # fmt: skip


def test_a_stock_goal_is_not_stored(monkeypatch):
    monkeypatch.setattr(
        sources, "amuta", lambda n, timeout=4: {"mission": STOCK, "address": "קפלן 9, ירושלים"}
    )
    saved = run.enrich("IL", "589990019", "עמותת דוגמה")
    assert saved.mission == "" and saved.address != ""


def test_a_stored_stock_goal_is_not_shown_and_is_not_real_content(switches):
    switches(show=True, index_unclaimed=True)
    stock = show.view(row("IL", "589990019", mission=STOCK))
    assert stock["mission"] == "" and stock["real"] is False
    assert show.indexable(stock) is False
    genuine = show.view(row("IL", "589990020", mission=GENUINE))
    assert genuine["mission"] == GENUINE and genuine["real"] is True
    assert show.indexable(genuine) is True


def test_sizes_come_from_revenue_and_unknown_sizes_go_last():
    sizes = {"1": 50_000, "2": 9_000_000, "3": None, "4": 700_000}
    order = ranking.by_size(
        ["1", "2", "3", "4"], lambda ein: {"revenue": sizes[ein]} if sizes[ein] else {}
    )
    assert order == ["2", "4", "1", "3"]
    assert ranking.by_size(["1", "2"], lambda ein: None) == ["1", "2"]


def test_the_us_batch_takes_the_biggest_not_the_first_filed(
    us_registry, monkeypatch, tmp_path, capsys
):
    from apps.orgs.enrich import irs990  # noqa: PLC0415

    index = {"990000001": ("a", "b", "990", -202401), "990000002": ("c", "d", "990", -202301)}
    monkeypatch.setattr(irs990, "load_index", lambda path: index)
    from apps.orgs.models import RegistryEntry  # noqa: PLC0415

    RegistryEntry.objects.filter(identifier=EIN_OTHER).update(
        identifier="990000002", city="Austin, TX"
    )
    revenue = {"990000001": 300_000, "990000002": 40_000_000}
    monkeypatch.setattr(sources, "propublica", lambda ein, timeout=4: {"revenue": revenue[ein]})
    call_command(
        "enrich_orgs",
        "US",
        "--city",
        "Austin, TX",
        "--limit",
        "1",
        "--index",
        str(tmp_path / "x.csv"),
        "--dry-run",
    )
    out = capsys.readouterr().out
    assert "990000002" in out and "990000001" not in out
    assert Enrichment.objects.count() == 0
