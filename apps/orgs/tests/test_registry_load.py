"""Registry loading tests: add, change and remove rows without rewriting unchanged ones, the safety limits, and the load_registry command."""

import zipfile

import pytest
from django.core.management import CommandError, call_command

from apps.orgs.models import RegistryEntry, RegistryKind, RegistryStatus
from apps.orgs.registry import adapter_for, loader
from apps.orgs.registry.base import Row

US = adapter_for("US")
ACTIVE, CHARITY = RegistryStatus.ACTIVE, RegistryKind.PUBLIC_CHARITY


def rows(*numbers, name="Example Group"):
    return [Row(n, f"{name} {n}", "Austin, TX", ACTIVE, CHARITY) for n in numbers]


def stored():
    return sorted(RegistryEntry.objects.filter(country="US").values_list("identifier", flat=True))


@pytest.mark.django_db
def test_a_first_load_adds_every_row():
    counts = loader.load(US, rows("990000001", "990000002", "990000003"), today="2026-10-01")
    assert (counts.read, counts.added, counts.changed, counts.unchanged, counts.removed) == (
        3,
        3,
        0,
        0,
        0,
    )
    assert stored() == ["990000001", "990000002", "990000003"]


@pytest.mark.django_db
def test_a_second_load_touches_only_what_changed():
    loader.load(US, rows("990000001", "990000002", "990000003"), today="2026-10-01")
    again = rows("990000001", "990000002", "990000004")
    again[1] = Row("990000002", "Example Renamed", "Dallas, TX", ACTIVE, CHARITY)
    counts = loader.load(US, again, today="2026-11-01")
    assert (counts.added, counts.changed, counts.unchanged, counts.removed) == (1, 1, 1, 1)
    assert stored() == ["990000001", "990000002", "990000004"]
    renamed = RegistryEntry.objects.get(country="US", identifier="990000002")
    assert renamed.name == "Example Renamed" and str(renamed.loaded_at) == "2026-11-01"
    assert (
        str(RegistryEntry.objects.get(country="US", identifier="990000001").loaded_at)
        == "2026-10-01"
    )


@pytest.mark.django_db
def test_a_load_never_touches_another_countrys_rows(il_registry):
    loader.load(US, rows("990000001"), today="2026-10-01")
    assert RegistryEntry.objects.filter(country="IL").count() == 2
    loader.load(US, rows("990000002"), today="2026-10-02", force=True)
    assert RegistryEntry.objects.filter(country="IL").count() == 2


@pytest.mark.django_db
def test_a_repeated_number_in_one_list_is_stored_once():
    counts = loader.load(US, rows("990000001", "990000001"), today="2026-10-01")
    assert counts.added == 1 and stored() == ["990000001"]


@pytest.mark.django_db
def test_a_list_that_would_remove_most_of_the_table_is_refused_unless_forced():
    loader.load(US, rows("990000001", "990000002", "990000003"), today="2026-10-01")
    with pytest.raises(loader.LoadError, match="failed download"):
        loader.load(US, rows("990000001"), today="2026-11-01")
    assert len(stored()) == 3
    counts = loader.load(US, rows("990000001"), today="2026-11-01", force=True)
    assert counts.removed == 2 and stored() == ["990000001"]


@pytest.mark.django_db
def test_an_empty_list_removes_nothing():
    loader.load(US, rows("990000001"), today="2026-10-01")
    with pytest.raises(loader.LoadError, match="empty"):
        loader.load(US, [], today="2026-11-01", force=True)
    assert stored() == ["990000001"]


@pytest.mark.django_db
def test_a_dry_run_counts_and_writes_nothing():
    loader.load(US, rows("990000001", "990000002"), today="2026-10-01")
    counts = loader.load(
        US, rows("990000001", "990000003"), today="2026-11-01", dry_run=True, force=True
    )
    assert (counts.added, counts.removed, counts.unchanged) == (1, 1, 1)
    assert stored() == ["990000001", "990000002"]


@pytest.mark.django_db
def test_a_partial_list_never_removes_anything():
    loader.load(US, rows("990000001", "990000002"), today="2026-10-01")
    counts = loader.load(US, rows("990000003"), today="2026-11-01", prune=False)
    assert counts.removed == 0 and stored() == ["990000001", "990000002", "990000003"]


@pytest.mark.django_db
def test_rows_are_removed_across_several_batches(monkeypatch):
    monkeypatch.setattr(loader, "BATCH", 2)
    numbers = [f"99000{n:04d}" for n in range(1, 8)]
    loader.load(US, rows(*numbers), today="2026-10-01")
    counts = loader.load(US, rows(*numbers[:3]), today="2026-11-01", force=True)
    assert counts.removed == 4 and stored() == numbers[:3]


@pytest.mark.django_db
def test_the_command_loads_a_local_copy_and_reports(tmp_path, capsys):
    path = tmp_path / "pub78.zip"
    with zipfile.ZipFile(path, "w") as bundle:
        bundle.writestr(
            "pub78.txt",
            "990000001|Example Food Bank Inc|Austin|TX|United States|PC\n"
            "990000002|Example Trust|Dallas|TX|United States|PF\n"
            "990000003|Example Youth League|Dallas|TX|United States|PC\n",
        )
    call_command("load_registry", "us", source="pub78", file=str(path))
    assert "2 read, 2 added, 0 changed, 0 unchanged, 0 removed" in capsys.readouterr().out
    assert stored() == ["990000001", "990000003"]
    call_command("load_registry", "US", source="pub78", file=str(path), dry_run=True)
    assert "Would change" in capsys.readouterr().out


@pytest.mark.django_db
def test_the_command_refuses_a_country_with_no_adapter_and_says_which_have_one():
    with pytest.raises(CommandError, match="IL, US"):
        call_command("load_registry", "FR")


@pytest.mark.django_db
def test_an_unreadable_source_is_reported_and_nothing_is_removed(tmp_path):
    loader.load(US, rows("990000001"), today="2026-10-01")
    with pytest.raises(CommandError, match="Could not read the list"):
        call_command("load_registry", "US", source="pub78", file=str(tmp_path / "missing.zip"))
    assert stored() == ["990000001"]
