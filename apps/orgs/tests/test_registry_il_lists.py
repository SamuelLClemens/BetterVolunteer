"""Israeli lists tests (H6): public-benefit companies are told from amutot (the newer list's status wins), the Registrar of Endowments' list is read, and each kind names its own source and number."""

import json

import pytest

from apps.orgs.models import RegistryEntry, RegistryKind, RegistryStatus
from apps.orgs.registry import adapter_for, loader

IL = adapter_for("IL")
AMUTOT, ENDOWMENTS = IL.source("amutot"), IL.source("endowments")
AMUTA, COMPANY_BOTH, COMPANY_ONLY, COMPANY_BY_NAME = (
    "589990506",
    "519990014",
    "519990022",
    "529990012",
)
ENDOWMENT, ENDOWMENT_2 = "599990017", "599990025"


def amuta(number, name, status="רשומה", city="חיפה", alt=""):
    return {"מספר עמותה": int(number), "שם עמותה בעברית": name, "שם עמותה באנגלית": alt, "סטטוס עמותה": status, "כתובת - ישוב": city}  # fmt: skip


def company(number, name, status="פעילה", city="נס ציונה", alt=""):
    return {"מספר חלצ": int(number), "שם חלצ בעברית": name, "שם חלצ באנגלית": alt, "סטטוס חלצ": status, "כתובת - ישוב": city}  # fmt: skip


def endowment(number, name, status="פעיל"):
    return {"מספר תיק": number, "שם הקדש": name, "סטטווס תיק": status}


def saved(tmp_path, content, name="copy.json"):
    path = tmp_path / name
    path.write_text(json.dumps(content, ensure_ascii=False))
    return str(path)


def by_id(rows):
    return {row.identifier: row for row in rows}


def test_a_company_is_told_from_an_amuta_by_the_companies_list_or_by_its_name(tmp_path):
    path = saved(tmp_path, {
        "amutot": [
            amuta(AMUTA, 'עמותת דוגמה (ע~ר)'),
            amuta(COMPANY_BOTH, "בית ספר לדוגמה בע~מ (חל~צ)"),
            amuta(COMPANY_BY_NAME, "מרכז לדוגמה בע~מ (חל~צ)"),
            amuta("589990019", "חלצים לדוגמה"),  # "חלצ" inside a longer word is not the marker
        ],
        "companies": [company(COMPANY_BOTH, "בית ספר לדוגמה בע~מ (חל~צ)")],
    })  # fmt: skip
    found = by_id(IL.fetch(path, "amutot"))
    assert found[AMUTA].kind == RegistryKind.ASSOCIATION
    assert found[COMPANY_BOTH].kind == RegistryKind.COMPANY
    assert found[COMPANY_BY_NAME].kind == RegistryKind.COMPANY
    assert found["589990019"].kind == RegistryKind.ASSOCIATION
    assert (
        found[COMPANY_BOTH].name == 'בית ספר לדוגמה בע"מ (חל"צ)'
    )  # the register's tildes become quotes


def test_where_both_lists_hold_a_number_the_newer_amutot_list_decides_the_status(tmp_path):
    path = saved(tmp_path, {
        "amutot": [amuta(COMPANY_BOTH, "חברה לדוגמה בע~מ (חל~צ)", status="מחוסלת מרצון", city="חיפה")],
        "companies": [company(COMPANY_BOTH, "שם ישן בע~מ (חל~צ)", status="פעילה", city="נס ציונה")],
    })  # fmt: skip
    (row,) = IL.fetch(path, "amutot")
    assert (row.status, row.name, row.city) == (
        RegistryStatus.INACTIVE,
        'חברה לדוגמה בע"מ (חל"צ)',
        "חיפה",
    )


def test_a_company_only_the_older_list_has_is_added_with_that_lists_own_words(tmp_path):
    path = saved(tmp_path, {
        "amutot": [amuta(AMUTA, "עמותת דוגמה")],
        "companies": [company(COMPANY_ONLY, "חברה ישנה בע~מ (חל~צ)", alt="Old Example Ltd (CC)"), company("5144468300", "מספר ארוך מדי"), company("519990015", "")],
    })  # fmt: skip
    found = by_id(IL.fetch(path, "amutot"))
    assert sorted(found) == sorted(
        [AMUTA, COMPANY_ONLY]
    )  # a ten-digit number and a nameless row are left out
    row = found[COMPANY_ONLY]
    assert (row.kind, row.status, row.name_alt) == (
        RegistryKind.COMPANY,
        RegistryStatus.ACTIVE,
        "Old Example Ltd (CC)",
    )


def test_a_saved_list_of_amutot_alone_still_loads_as_before(tmp_path):
    rows = list(IL.fetch(saved(tmp_path, [amuta(AMUTA, "עמותת דוגמה")]), "amutot"))
    assert [(row.identifier, row.kind) for row in rows] == [(AMUTA, RegistryKind.ASSOCIATION)]


def test_endowments_are_read_with_their_status_and_no_city(tmp_path):
    path = saved(tmp_path, [
        endowment(ENDOWMENT, "הקדש לדוגמה-קרן לב~י"),
        endowment(ENDOWMENT_2, "הקדש ישן", status="לא פעיל"),
        endowment("599990018", "ספרה שגויה"),
        endowment("599990033", ""),
    ])  # fmt: skip
    rows = list(IL.fetch(path, "endowments"))
    assert [(row.identifier, row.status) for row in rows] == [
        (ENDOWMENT, RegistryStatus.ACTIVE),
        (ENDOWMENT_2, RegistryStatus.INACTIVE),
    ]
    assert (
        rows[0].name == 'הקדש לדוגמה-קרן לב"י'
        and rows[0].city == ""
        and rows[0].kind == RegistryKind.ENDOWMENT
    )


def test_each_kind_names_its_source_and_its_number(db):
    RegistryEntry.objects.bulk_create([
        RegistryEntry(country="IL", identifier=AMUTA, name="עמותת דוגמה", city="", status=1, kind=RegistryKind.ASSOCIATION, loaded_at="2026-11-01"),
        RegistryEntry(country="IL", identifier=COMPANY_BOTH, name="חברה לדוגמה", city="", status=1, kind=RegistryKind.COMPANY, loaded_at="2026-11-01"),
        RegistryEntry(country="IL", identifier=ENDOWMENT, name="הקדש לדוגמה", city="", status=1, kind=RegistryKind.ENDOWMENT, loaded_at="2026-11-01"),
    ])  # fmt: skip
    amuta_hit, company_hit, endowment_hit = (IL.lookup(n) for n in (AMUTA, COMPANY_BOTH, ENDOWMENT))
    assert (amuta_hit.kind, amuta_hit.identifier_name) == (
        "Registered association (amuta)",
        "amuta number",
    )
    assert (company_hit.kind, company_hit.identifier_name) == (
        "Public-benefit company",
        "company number",
    )
    assert (
        company_hit.source
        == amuta_hit.source
        == "Registrar of Amutot, Ministry of Justice (data.gov.il)"
    )
    assert (endowment_hit.kind, endowment_hit.identifier_name) == (
        "Public endowment",
        "endowment file number",
    )
    assert endowment_hit.source.endswith(
        "(data.gov.il), Creative Commons Attribution"
    )  # the licence asks for the source to be named
    assert "Creative Commons" in ENDOWMENTS.licence and "Other (Open)" in AMUTOT.licence


def test_the_not_found_line_names_every_list_of_the_country():
    assert IL.source_names == (
        "Registrar of Amutot, Ministry of Justice (data.gov.il), "
        "Registrar of Endowments, Ministry of Justice (data.gov.il), Creative Commons Attribution"
    )


def load(tmp_path, source, content, today):
    path = saved(tmp_path, content, f"{source.key}.json")
    return loader.load(IL, IL.fetch(path, source.key), today=today, source=source)


@pytest.mark.django_db
def test_the_amutot_load_relabels_a_stored_company_in_place_and_leaves_endowments_alone(tmp_path):
    RegistryEntry.objects.create(  # the table as it was before H6: a company stored as an association
        country="IL", identifier=COMPANY_BOTH, name='חברה לדוגמה בע"מ (חל"צ)', city="חיפה",
        status=RegistryStatus.ACTIVE, kind=RegistryKind.ASSOCIATION, loaded_at="2026-10-01",
    )  # fmt: skip
    listed = [endowment(ENDOWMENT, "הקדש לדוגמה")]
    load(tmp_path, ENDOWMENTS, listed, "2026-11-01")
    amutot = [amuta(COMPANY_BOTH, "חברה לדוגמה בע~מ (חל~צ)"), amuta(AMUTA, "עמותת דוגמה")]
    counts = load(tmp_path, AMUTOT, amutot, "2026-11-02")
    assert (counts.added, counts.changed, counts.removed) == (
        1,
        1,
        0,
    )  # relabelled, not removed and added again
    assert (
        RegistryEntry.objects.get(country="IL", identifier=COMPANY_BOTH).kind
        == RegistryKind.COMPANY
    )
    again = load(tmp_path, ENDOWMENTS, listed, "2026-11-03")
    assert (again.unchanged, again.removed, again.skipped) == (1, 0, 0)


@pytest.mark.django_db
def test_a_number_the_two_registers_share_stays_with_the_first_to_load_it(tmp_path):
    load(tmp_path, AMUTOT, [amuta(COMPANY_BOTH, "חברה לדוגמה")], "2026-11-01")
    counts = load(tmp_path, ENDOWMENTS, [endowment(COMPANY_BOTH, "הקדש באותו מספר")], "2026-11-01")
    assert (counts.skipped, counts.added) == (1, 0)
    assert RegistryEntry.objects.get(country="IL", identifier=COMPANY_BOTH).name == "חברה לדוגמה"
