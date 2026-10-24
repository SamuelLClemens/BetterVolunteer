"""Registry adapter tests: identifier shapes, reading the official lists (from small synthetic copies) and the country table."""

import json
import zipfile

import pytest

from apps.orgs.models import RegistryKind, RegistryStatus
from apps.orgs.registry import ADAPTERS, InvalidIdentifier, adapter_for
from apps.orgs.registry.il import check_digit_ok, clean_text
from apps.orgs.registry.us import parse_line

US, IL = adapter_for("US"), adapter_for("IL")


def test_adapters_are_keyed_by_country_and_other_countries_have_none():
    assert set(ADAPTERS) == {"US", "IL"}
    assert adapter_for("FR") is None and adapter_for("other") is None


@pytest.mark.parametrize("raw", ["99-0000001", "990000001", " 99 0000001 ", "99.0000001"])
def test_a_us_number_is_normalised_with_or_without_the_dash(raw):
    assert US.clean(raw) == "990000001"


@pytest.mark.parametrize("raw", ["99-000000", "99-00000012", "ab-cdefghi", "12-34567x9", ""])
def test_a_bad_us_number_is_refused_with_a_message(raw):
    with pytest.raises(InvalidIdentifier, match="EIN"):
        US.clean(raw)


@pytest.mark.parametrize("raw", ["58-999001-9", "589990019", "58 999001 9"])
def test_an_israeli_number_is_normalised_and_its_check_digit_verified(raw):
    assert IL.clean(raw) == "589990019"


@pytest.mark.parametrize("raw", ["589990018", "58999001", "5899900190", "amuta", "000000000"])
def test_a_bad_amuta_number_is_refused(raw):
    with pytest.raises(InvalidIdentifier, match="amuta"):
        IL.clean(raw)


def test_check_digit():
    assert check_digit_ok("589990019") and not check_digit_ok("589990010")


def test_each_adapter_names_its_number_and_shows_only_the_last_four():
    assert str(US.identifier_name) == "EIN" and str(IL.identifier_name) == "amuta number"
    assert US.mask("990000001") == "0001" and IL.mask("589990019") == "0019"


def test_only_public_charities_are_read_from_publication_78():
    keep = "990000001|Example Food Bank Inc|AUSTIN|TX|United States|PC"
    row = parse_line(keep)
    assert (row.identifier, row.name, row.city) == (
        "990000001",
        "Example Food Bank Inc",
        "Austin, TX",
    )
    assert (row.status, row.kind) == (RegistryStatus.ACTIVE, RegistryKind.PUBLIC_CHARITY)
    for skipped in (
        "990000002|Example Family Trust|Dallas|TX|United States|PF",  # private foundation
        "990000003|Example Group|Dallas|TX|United States|PC,LODGE",
        "99000004|Short Number|Dallas|TX|United States|PC",
        "990000005||Dallas|TX|United States|PC",  # no name
        "not a record",
        "",
    ):
        assert parse_line(skipped) is None


def test_publication_78_is_read_from_a_zip_or_plain_text(tmp_path):
    text = "\n\n990000001|Example Food Bank Inc|Austin|TX|United States|PC\n990000002|Example Trust|Dallas|TX|United States|PF\n"
    plain = tmp_path / "pub78.txt"
    plain.write_text(text)
    packed = tmp_path / "pub78.zip"
    with zipfile.ZipFile(packed, "w") as bundle:
        bundle.writestr("data-download-pub78.txt", text)
    for path in (plain, packed):
        assert [row.identifier for row in US.fetch(str(path))] == ["990000001"]


def test_the_registrars_tildes_become_quotes_and_commas():
    assert clean_text("משעולים (ע~ר)") == 'משעולים (ע"ר)'
    assert clean_text("אקים חיפה~ אגודה") == "אקים חיפה, אגודה"
    assert clean_text(None) == ""


def test_the_israeli_list_maps_status_and_skips_unusable_rows(tmp_path):
    records = [
        {"מספר עמותה": 589990019, "שם עמותה בעברית": "עמותת דוגמה (ע~ר)", "שם עמותה באנגלית": "Example Association (R.A.)", "סטטוס עמותה": "רשומה", "כתובת - ישוב": "חיפה"},
        {"מספר עמותה": 589990027, "שם עמותה בעברית": "עמותה ישנה", "שם עמותה באנגלית": "", "סטטוס עמותה": "נמחקה", "כתובת - ישוב": ""},
        {"מספר עמותה": 589990018, "שם עמותה בעברית": "ספרה שגויה", "שם עמותה באנגלית": "", "סטטוס עמותה": "רשומה", "כתובת - ישוב": "חיפה"},
        {"מספר עמותה": 589990035, "שם עמותה בעברית": "", "שם עמותה באנגלית": "", "סטטוס עמותה": "רשומה", "כתובת - ישוב": "חיפה"},
    ]  # fmt: skip
    path = tmp_path / "amutot.json"
    path.write_text(json.dumps(records, ensure_ascii=False))
    rows = list(IL.fetch(str(path)))
    assert [(r.identifier, r.status) for r in rows] == [
        ("589990019", RegistryStatus.ACTIVE),
        ("589990027", RegistryStatus.INACTIVE),
    ]
    assert rows[0].name == 'עמותת דוגמה (ע"ר)' and rows[0].name_alt == "Example Association (R.A.)"
    assert rows[0].kind == RegistryKind.ASSOCIATION


def test_downloads_must_use_https():
    with pytest.raises(ValueError, match="https"):
        US.get("http://example.com/list.zip")


def test_lookup_returns_the_register_words_or_none(us_registry, il_registry):
    hit = US.lookup("990000001")
    assert (hit.name, hit.city, hit.status, hit.kind) == (
        "Example Food Bank Inc",
        "Austin, TX",
        "active",
        "Public charity",
    )
    assert US.lookup("990000099") is None
    assert IL.lookup("589990027").status == "inactive"
    assert IL.lookup("589990019").name_alt == "Example Association (R.A.)"
    assert US.lookup("589990019") is None  # a number is looked up only in its own country
