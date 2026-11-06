"""Registry sources tests (H6): each list loads, changes and removes only the kinds it supplies, a number two lists share goes to the better one, and the command says which list it reads."""

import io

import pytest
from django.core.management import CommandError, call_command
from django.db import connection

from apps.orgs.models import RegistryEntry, RegistryKind, RegistryStatus
from apps.orgs.registry import adapter_for, loader, size
from apps.orgs.registry.base import Row

US = adapter_for("US")
PUB78, BMF = US.source("pub78"), US.source("bmf")
ACTIVE, CHARITY = RegistryStatus.ACTIVE, RegistryKind.PUBLIC_CHARITY
SUBORDINATE, CHURCH = RegistryKind.GROUP_SUBORDINATE, RegistryKind.CHURCH


def rows(kind, *numbers):
    return [Row(n, f"Example {kind.label} {n}", "Austin, TX", ACTIVE, kind) for n in numbers]


def stored(kind=None):
    found = RegistryEntry.objects.filter(country="US")
    return sorted((found.filter(kind=kind) if kind else found).values_list("identifier", flat=True))


def load(source, found, **options):
    return loader.load(US, found, today="2026-11-01", source=source, **options)


@pytest.mark.django_db
def test_loading_one_list_never_removes_or_changes_the_other_lists_rows():
    load(PUB78, rows(CHARITY, "990000001", "990000002", "990000003"))
    counts = load(BMF, rows(SUBORDINATE, "990100001", "990100002") + rows(CHURCH, "990100003"))
    assert (counts.added, counts.removed, counts.skipped) == (3, 0, 0)
    assert stored(CHARITY) == ["990000001", "990000002", "990000003"]
    load(
        PUB78, rows(CHARITY, "990000001", "990000002", "990000003")
    )  # the monthly refresh of Publication 78
    assert stored(SUBORDINATE) == ["990100001", "990100002"] and stored(CHURCH) == ["990100003"]


@pytest.mark.django_db
def test_each_list_removes_only_its_own_vanished_rows():
    load(PUB78, rows(CHARITY, "990000001", "990000002", "990000003"))
    load(BMF, rows(SUBORDINATE, "990100001", "990100002", "990100003"))
    counts = load(BMF, rows(SUBORDINATE, "990100001", "990100002"))
    assert counts.removed == 1 and stored(SUBORDINATE) == ["990100001", "990100002"]
    assert len(stored(CHARITY)) == 3
    counts = load(PUB78, rows(CHARITY, "990000001", "990000002"))
    assert counts.removed == 1 and len(stored(SUBORDINATE)) == 2


@pytest.mark.django_db
def test_the_shrink_guard_looks_only_at_the_rows_of_the_list_being_loaded():
    load(PUB78, rows(CHARITY, *[f"99000{n:04d}" for n in range(1, 9)]))
    load(BMF, rows(SUBORDINATE, "990100001", "990100002", "990100003"))
    with pytest.raises(loader.LoadError, match="failed download"):
        load(BMF, rows(SUBORDINATE, "990100001"))  # 2 of 3 gone, though only 2 of 11 rows overall
    assert len(stored(SUBORDINATE)) == 3
    counts = load(
        PUB78, rows(CHARITY, *[f"99000{n:04d}" for n in range(1, 8)])
    )  # one of eight gone
    assert counts.removed == 1


@pytest.mark.django_db
def test_a_number_publication_78_lists_is_never_taken_by_the_bmf():
    load(PUB78, rows(CHARITY, "990000001"))
    counts = load(BMF, rows(CHURCH, "990000001", "990100001"))
    assert (counts.read, counts.added, counts.changed, counts.skipped) == (2, 1, 0, 1)
    assert RegistryEntry.objects.get(country="US", identifier="990000001").kind == CHARITY
    assert stored(CHURCH) == ["990100001"]


@pytest.mark.django_db
def test_publication_78_takes_over_a_number_it_now_lists_and_the_bmf_then_leaves_it_alone():
    load(BMF, rows(CHURCH, "990100001", "990100002"))
    counts = load(PUB78, rows(CHARITY, "990100001", "990000005"))
    assert (counts.added, counts.changed, counts.skipped) == (1, 1, 0)
    assert RegistryEntry.objects.get(country="US", identifier="990100001").kind == CHARITY
    again = load(BMF, rows(CHURCH, "990100001", "990100002"))
    assert (again.skipped, again.removed, again.changed) == (
        1,
        0,
        0,
    )  # not removed, not changed back
    assert RegistryEntry.objects.get(country="US", identifier="990100001").kind == CHARITY


@pytest.mark.django_db
def test_a_dry_run_counts_the_skipped_and_writes_nothing():
    load(PUB78, rows(CHARITY, "990000001"))
    counts = load(BMF, rows(CHURCH, "990000001", "990100001"), dry_run=True)
    assert (counts.added, counts.skipped) == (1, 1) and stored(CHURCH) == []


@pytest.mark.django_db
def test_a_list_made_only_of_numbers_held_elsewhere_is_refused_as_a_failed_download():
    load(PUB78, rows(CHARITY, "990000001"))
    load(BMF, rows(CHURCH, "990100001"))
    with pytest.raises(loader.LoadError, match="failed download"):
        load(BMF, rows(CHURCH, "990000001"))
    assert stored(CHURCH) == ["990100001"]


def lines(*records):
    header = "EIN,NAME,CITY,STATE,SUBSECTION,AFFILIATION,DEDUCTIBILITY,FOUNDATION,STATUS\n"
    return header + "\n".join(records) + "\n"


@pytest.mark.django_db
def test_the_command_loads_every_list_in_order_and_names_each(monkeypatch, capsys):
    monkeypatch.setattr(US, "get", lambda url, timeout=120: io.BytesIO(
        lines("990100001,Example Chapel,Austin,TX,03,9,1,10,01").encode()
        if "irs-soi" in url else b"990000001|Example Food Bank Inc|Austin|TX|United States|PC\n"
    ))  # fmt: skip
    call_command("load_registry", "US")
    out = capsys.readouterr().out
    assert out.index("Loading US pub78") < out.index("Loading US bmf")
    assert "Licence: No licence or use restriction stated" in out
    assert stored(CHARITY) == ["990000001"] and stored(CHURCH) == ["990100001"]


@pytest.mark.django_db
def test_the_command_loads_one_list_from_a_local_copy(tmp_path, capsys):
    (tmp_path / "eo1.csv").write_text(lines("990100001,Example Chapel,Austin,TX,03,9,1,10,01"))
    call_command("load_registry", "US", source="bmf", file=str(tmp_path))
    assert "(bmf): 1 read, 1 added, 0 changed, 0 unchanged, 0 removed." in capsys.readouterr().out
    assert stored() == ["990100001"]


@pytest.mark.django_db
def test_a_saved_copy_needs_to_say_which_list_it_is():
    with pytest.raises(CommandError, match="Say which list the file is"):
        call_command("load_registry", "US", file="copy.zip")
    with pytest.raises(CommandError, match="no list 'guidestar'"):
        call_command("load_registry", "US", source="guidestar")


@pytest.mark.django_db
def test_the_size_is_read_where_the_database_reports_it_and_said_not_measured_elsewhere(
    tmp_path, capsys
):
    (tmp_path / "eo1.csv").write_text(lines("990100001,Example Chapel,Austin,TX,03,9,1,10,01"))
    call_command("load_registry", "US", source="bmf", file=str(tmp_path))
    out = capsys.readouterr().out
    if connection.vendor == "postgresql":  # the real query, on the CI database
        database, table = size.read_bytes()  # bytes: in MB a small table can read 0.0 (below)
        assert database > 0 and table > 0
        assert "Size before: database" in out and "Size after: database" in out
    else:
        assert size.read_bytes() is None and size.read() is None
        assert "Size before: not measured" in out and "Size after: not measured" in out


def test_the_size_in_megabytes_is_the_bytes_rounded_to_one_decimal(monkeypatch):
    monkeypatch.setattr(size, "read_bytes", lambda: (13_212_345, 32_768))  # four 8 KB pages
    assert size.read() == (12.6, 0.0)  # a table this small reads 0.0: the test above asks the bytes


@pytest.mark.django_db
def test_a_load_prints_the_size_before_and_after(monkeypatch, tmp_path, capsys):
    reads = iter(
        [(500.0, 176.0), (500.0, 176.0), (530.0, 206.0)]
    )  # before; the check before the list; after
    monkeypatch.setattr(size, "read", lambda: next(reads))
    (tmp_path / "eo1.csv").write_text(lines("990100001,Example Chapel,Austin,TX,03,9,1,10,01"))
    call_command("load_registry", "US", source="bmf", file=str(tmp_path))
    out = capsys.readouterr().out
    assert "Size before: database 500.0 MB, register table 176.0 MB." in out
    assert "Size after: database 530.0 MB, register table 206.0 MB." in out


@pytest.mark.django_db
def test_a_load_does_not_start_when_the_list_could_take_the_database_past_700_mb(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(size, "read", lambda: (665.0, 200.0))
    (tmp_path / "eo1.csv").write_text(lines("990100001,Example Chapel,Austin,TX,03,9,1,10,01"))
    with pytest.raises(CommandError, match="past the 700 MB limit"):
        call_command("load_registry", "US", source="bmf", file=str(tmp_path))
    assert stored() == []
    call_command(
        "load_registry", "US", source="bmf", file=str(tmp_path), dry_run=True
    )  # counting writes nothing, so it may run
