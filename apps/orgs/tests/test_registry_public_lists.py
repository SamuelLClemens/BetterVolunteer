"""Further open lists tests (L7): US public schools and libraries, Israeli local authorities and institutions. Built on made-up files and OFF: nothing loads until data/registry_lists.json says so, and each list has its licence line and its legal item recorded."""

import json
import re
from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from apps.orgs.models import PUBLIC_KINDS, RegistryEntry, RegistryKind, RegistryStatus
from apps.orgs.registry import adapter_for, gate, il_public, loader, us_public

from .conftest import _entry, url

ROOT = Path(__file__).resolve().parents[3]
US, IL = adapter_for("US"), adapter_for("IL")
SCHOOLS = (
    "NCESSCH,SCH_NAME,LCITY,ST,SY_STATUS,PHONE,LSTREET1,WEBSITE\n"
    "100000000001,Example Elementary School,AUSTIN,TX,1,555-0100,1 Example Way,example.test\n"
    "100000000002,Example Closed School,AUSTIN,TX,2,555-0101,2 Example Way,example.test\n"
    "100000000003,Example Future School,DALLAS,TX,7,555-0102,3 Example Way,example.test\n"
    "100000000004,Example New School,DALLAS,TX,3,555-0103,4 Example Way,example.test\n"
    "12345,Example Short Id School,DALLAS,TX,1,555-0104,5 Example Way,example.test\n"
)
LIBRARIES = (
    "FSCSKEY,LIBNAME,CITY,STABR,C_FSCS,STATSTRU,PHONE,ADDRESS\n"
    "XX0001,Example Public Library,AUSTIN,TX,Y,00,555-0200,1 Example Way\n"
    "XX0002,Example Not A Library,AUSTIN,TX,N,00,555-0201,2 Example Way\n"
    "XX0003,Example Closed For Now,DALLAS,TX,Y,23,555-0202,3 Example Way\n"
    "XX00,Example Short Key,DALLAS,TX,Y,00,555-0203,4 Example Way\n"
)
AUTHORITIES = [
    {"LocalAuthorityCode": 2710, "LocalAuthorityName": "עיר לדוגמה", "LocalAuthorityLongName": "עיריית עיר לדוגמה"},
    {"LocalAuthorityCode": 70, "LocalAuthorityName": "מועצה לדוגמה", "LocalAuthorityLongName": ""},
    {"LocalAuthorityCode": "x", "LocalAuthorityName": "לא תקין", "LocalAuthorityLongName": ""},
]  # fmt: skip
INSTITUTIONS = [
    {"SEMEL_MOSAD": 123456, "SHEM_MOSAD": "בית ספר לדוגמה", "ISV_SHEM_ISHUV": "עיר לדוגמה", "TEUR_STATUS": "פעיל", "X": 1, "Y": 2},
    {"SEMEL_MOSAD": 2710, "SHEM_MOSAD": "גן לדוגמה", "ISV_SHEM_ISHUV": "עיר לדוגמה", "TEUR_STATUS": "פעיל"},
    {"SEMEL_MOSAD": 999999, "SHEM_MOSAD": "מוסד סגור", "ISV_SHEM_ISHUV": "עיר לדוגמה", "TEUR_STATUS": "סגור"},
]  # fmt: skip


def switched_on(monkeypatch, *keys):
    monkeypatch.setattr(gate, "is_on", lambda key: key in keys)


def stored(country, kind):
    found = RegistryEntry.objects.filter(country=country, kind=kind)
    return sorted(found.values_list("identifier", flat=True))


# --- The reading, on made-up files ------------------------------------------------------------------


def test_schools_read_only_open_ones_and_only_five_columns():
    rows = list(us_public.school_rows(SCHOOLS.splitlines(keepends=True)))
    assert [r.identifier for r in rows] == ["100000000001", "100000000004"]
    assert rows[0].name == "Example Elementary School" and rows[0].city == "Austin, TX"
    assert all(
        r.kind == RegistryKind.PUBLIC_SCHOOL and r.status == RegistryStatus.ACTIVE for r in rows
    )
    assert (
        "555" not in repr(rows)
        and "Example Way" not in repr(rows)
        and "example.test" not in repr(rows)
    )
    source = Path(us_public.__file__).read_text(encoding="utf-8")
    assert not any(word in source for word in ("PHONE", "STREET", "WEBSITE", "ADDRESS"))


def test_libraries_read_systems_that_meet_the_definition_and_are_not_closed():
    rows = list(us_public.library_rows(LIBRARIES.splitlines(keepends=True)))
    assert [r.identifier for r in rows] == ["XX0001"]
    assert rows[0].kind == RegistryKind.PUBLIC_LIBRARY and rows[0].city == "Austin, TX"
    assert "555" not in repr(rows)


def test_authorities_and_institutions_get_a_letter_so_their_numbers_never_meet():
    authorities = list(il_public.authority_rows(AUTHORITIES))
    institutions = list(il_public.school_rows(INSTITUTIONS))
    assert [(r.identifier, r.name, r.city) for r in authorities] == [
        ("A2710", "עיריית עיר לדוגמה", "עיר לדוגמה"),
        ("A70", "מועצה לדוגמה", "מועצה לדוגמה"),
    ]
    assert [r.identifier for r in institutions] == [
        "S123456",
        "S2710",
    ]  # the closed one is left out
    assert (
        "X" not in il_public.SCHOOL_FIELDS and "Y" not in il_public.SCHOOL_FIELDS
    )  # coordinates are never read


def test_every_list_is_of_institutions_never_of_people():
    columns = set(us_public.SCHOOL_COLUMNS + us_public.LIBRARY_COLUMNS)
    columns |= set(il_public.AUTHORITY_FIELDS + il_public.SCHOOL_FIELDS)
    assert not {
        c for c in columns if re.search(r"PRINC|DIRECTOR|CONTACT|EMAIL|MAIL|PHONE|TEL", c, re.I)
    }


# --- Off until switched on -----------------------------------------------------------------------


def test_the_shipped_file_has_every_further_list_off_and_marked_draft():
    data = json.loads((ROOT / "data" / "registry_lists.json").read_text(encoding="utf-8"))
    assert data["_status"] == "DRAFT: founder to confirm"
    gated = [s for adapter in (US, IL) for s in adapter.sources if s.gate]
    assert sorted(s.gate for s in gated) == sorted(data["lists"]) and len(gated) == 4
    assert all(line["enabled"] is False for line in data["lists"].values())
    assert not any(gate.is_on(s.gate) for s in gated)
    assert not set(s.gate for s in gated) & {s.gate for s in US.live_sources + IL.live_sources}


def test_every_further_list_has_its_licence_line_and_legal_item_recorded():
    plan = (ROOT / "docs" / "PLAN.md").read_text(encoding="utf-8")
    research = (ROOT / "docs" / "RESEARCH.md").read_text(encoding="utf-8")
    for key, line in gate.lists().items():
        assert re.search(rf"^{line['legal_item']}\. ", plan, re.M), (
            f"{key}: legal item missing in PLAN.md"
        )
        assert f"`{key}`" in research, f"{key}: licence line missing in RESEARCH.md"


def test_a_switch_that_is_not_true_or_false_is_an_error(tmp_path, monkeypatch):
    bad = tmp_path / "lists.json"
    bad.write_text('{"lists": {"nces_schools": {"enabled": "yes"}}}', encoding="utf-8")
    monkeypatch.setattr(gate, "SOURCE", bad)
    gate.lists.cache_clear()
    try:
        with pytest.raises(ValueError, match="enabled must be true or false"):
            gate.lists()
    finally:
        gate.lists.cache_clear()


@pytest.mark.django_db
def test_the_command_refuses_a_list_that_is_off_and_names_the_legal_item(tmp_path):
    path = tmp_path / "schools.csv"
    path.write_text(SCHOOLS, encoding="utf-8")
    for source, item in (("nces_schools", 51), ("imls_libraries", 52)):
        with pytest.raises(CommandError, match=f"switched off.*legal item {item}"):
            call_command("load_registry", "US", source=source, file=str(path))
    with pytest.raises(CommandError, match="legal item 53"):
        call_command("load_registry", "IL", source="il_authorities", file=str(path))
    assert RegistryEntry.objects.count() == 0


@pytest.mark.django_db
def test_loading_a_whole_country_skips_the_lists_that_are_off(monkeypatch):
    asked = []

    def fetch(path, key):
        asked.append(key)
        kind = RegistryKind.PUBLIC_CHARITY if key == "pub78" else RegistryKind.CHURCH
        return iter(
            [
                us_public.Row(
                    f"99000000{len(asked)}", "Example", "Austin, TX", RegistryStatus.ACTIVE, kind
                )
            ]
        )

    monkeypatch.setattr(US, "fetch", fetch)
    call_command("load_registry", "US")
    assert asked == ["pub78", "bmf"]


def test_a_list_that_is_off_is_not_named_as_a_source_or_found_by_number(client, db):
    RegistryEntry.objects.bulk_create(
        [
            _entry("US", "990000001", "Example Charity", "Austin, TX", RegistryStatus.ACTIVE, RegistryKind.PUBLIC_CHARITY),
            _entry("US", "100000000001", "Example Elementary School", "Austin, TX", RegistryStatus.ACTIVE, RegistryKind.PUBLIC_SCHOOL),
        ]
    )  # fmt: skip
    assert "Common Core" not in US.source_names and "Library" not in US.source_names
    assert not US.is_listed("100000000001")
    assert client.get(url("listed", country="US", number="100000000001")).status_code == 404


# --- Switched on (in the test only) -------------------------------------------------------------------


@pytest.mark.django_db
def test_a_list_that_is_on_loads_from_a_saved_copy_and_touches_only_its_own_kind(
    tmp_path, monkeypatch
):
    switched_on(monkeypatch, "nces_schools")
    RegistryEntry.objects.bulk_create(
        [_entry("US", "990000001", "Example Charity", "Austin, TX", RegistryStatus.ACTIVE, RegistryKind.PUBLIC_CHARITY)]
    )  # fmt: skip
    path = tmp_path / "schools.csv"
    path.write_text(SCHOOLS, encoding="utf-8")
    call_command("load_registry", "US", source="nces_schools", file=str(path))
    assert stored("US", RegistryKind.PUBLIC_SCHOOL) == ["100000000001", "100000000004"]
    assert stored("US", RegistryKind.PUBLIC_CHARITY) == ["990000001"]
    path.write_text(
        SCHOOLS.replace("100000000004,Example New School", "100000000009,Example Other School"),
        encoding="utf-8",
    )
    counts = loader.load(
        US,
        us_public.school_rows(us_public.lines(US, str(path), "")),
        source=US.source("nces_schools"),
        force=True,
    )
    assert (counts.added, counts.removed) == (1, 1)
    assert stored("US", RegistryKind.PUBLIC_CHARITY) == [
        "990000001"
    ]  # another list's row is never removed
    assert "National Center for Education Statistics" in US.source_names


@pytest.mark.django_db
def test_a_school_has_a_page_with_no_claim_and_is_found_by_its_number(client, monkeypatch):
    switched_on(monkeypatch, "nces_schools")
    RegistryEntry.objects.bulk_create(
        [_entry("US", "100000000001", "Example Elementary School", "Austin, TX", RegistryStatus.ACTIVE, RegistryKind.PUBLIC_SCHOOL)]
    )  # fmt: skip
    response = client.get(url("listed", country="US", number="100000000001"))
    html = response.content.decode()
    assert response.status_code == 200 and "Example Elementary School" in html
    assert "I work here" not in html and "Public school (NCES school ID ending 0001)" in html
    found = client.get(url("find") + "?country=US&q=100000000001").content.decode()
    assert "Example Elementary School" in found


@pytest.mark.django_db
def test_israeli_numbers_of_two_lists_do_not_meet(monkeypatch):
    switched_on(monkeypatch, "il_authorities", "il_schools")
    loader.load(IL, il_public.authority_rows(AUTHORITIES), source=IL.source("il_authorities"))
    loader.load(IL, il_public.school_rows(INSTITUTIONS), source=IL.source("il_schools"))
    assert stored("IL", RegistryKind.LOCAL_AUTHORITY) == ["A2710", "A70"]
    assert stored("IL", RegistryKind.EDUCATION_INSTITUTION) == ["S123456", "S2710"]
    assert IL.is_listed("A2710") and IL.is_listed("S123456") and not IL.is_listed("2710")


def test_the_four_kinds_are_public_kinds():
    assert set(PUBLIC_KINDS) == {7, 8, 9, 10}
