"""IRS EO BMF tests (H6): which records make an entry, that no street or care-of name is ever read, reading a local copy or the four downloads."""

import io

import pytest

from apps.orgs.models import RegistryKind, RegistryStatus
from apps.orgs.registry import adapter_for, bmf

US = adapter_for("US")
HEADER = (
    "EIN,NAME,ICO,STREET,CITY,STATE,ZIP,GROUP,SUBSECTION,AFFILIATION,CLASSIFICATION,RULING,"
    "DEDUCTIBILITY,FOUNDATION,ACTIVITY,ORGANIZATION,STATUS,TAX_PERIOD,ASSET_CD,INCOME_CD,"
    "FILING_REQ_CD,PF_FILING_REQ_CD,ACCT_PD,ASSET_AMT,INCOME_AMT,REVENUE_AMT,NTEE_CD,SORT_NAME"
)
STREET, CARE_OF = "1 Synthetic Street", "Pat Example"  # must never reach a Row or the table


def record(
    ein,
    name,
    subsection="03",
    affiliation="9",
    deductible="1",
    foundation="15",
    status="01",
    city="AUSTIN",
):
    return (
        f"{ein},{name},{CARE_OF},{STREET},{city},TX,78701-0000,1234,{subsection},{affiliation},7000,"
        f"200001,{deductible},{foundation},001000000,1,{status},202512,0,0,06,0,12,,,,,SORT"
    )  # fmt: skip


def file_text(*records):
    return "\n".join([HEADER, *records]) + "\n"


def read(*records):
    return list(bmf.rows(io.StringIO(file_text(*records))))


@pytest.mark.parametrize(
    ("codes", "kind"),
    [
        (
            dict(foundation="10", affiliation="3"),
            RegistryKind.CHURCH,
        ),  # a church that applied for itself
        (
            dict(foundation="10", affiliation="9"),
            RegistryKind.CHURCH,
        ),  # a church under a group ruling: the church label is the more useful
        (dict(foundation="15", affiliation="9"), RegistryKind.GROUP_SUBORDINATE),
        (dict(foundation="16", affiliation="9"), RegistryKind.GROUP_SUBORDINATE),
        (
            dict(foundation="15", affiliation="3"),
            None,
        ),  # an independent charity: Publication 78 lists it
        (dict(foundation="15", affiliation="6"), None),  # the group's parent
        (dict(foundation="03", affiliation="9"), None),  # private operating foundation
        (dict(foundation="04", affiliation="9"), None),  # private non-operating foundation
        (dict(foundation="00", affiliation="9"), None),  # not a 501(c)(3)
        (dict(foundation="09", affiliation="9"), None),  # suspense
        (dict(subsection="07", foundation="15"), None),  # a 501(c)(7) social club
        (dict(deductible="2", foundation="15"), None),  # contributions not deductible
        (dict(status="02", foundation="15"), None),  # conditional exemption
    ],
)
def test_only_current_deductible_public_subordinates_and_churches_make_an_entry(codes, kind):
    rows = read(record("990100001", "EXAMPLE CHAPEL", **codes))
    assert [row.kind for row in rows] == ([kind] if kind else [])


def test_an_entry_carries_the_register_words_and_nothing_else():
    (row,) = read(record("990100001", "EXAMPLE CHAPEL OF AUSTIN", foundation="10"))
    assert (row.identifier, row.name, row.city) == (
        "990100001",
        "EXAMPLE CHAPEL OF AUSTIN",
        "Austin, TX",
    )
    assert (row.status, row.name_alt) == (RegistryStatus.ACTIVE, "")
    assert STREET not in repr(row) and CARE_OF not in repr(
        row
    )  # the street and the care-of person are never read


def test_the_columns_are_found_by_name_not_by_place():
    shuffled = (
        "NAME,EIN,STATE,CITY,STATUS,SUBSECTION,AFFILIATION,DEDUCTIBILITY,FOUNDATION,ICO,STREET\n"
    )
    shuffled += "Example Hall,990100002,TX,Dallas,01,03,9,1,15,Pat Example,1 Synthetic Street\n"
    (row,) = bmf.rows(io.StringIO(shuffled))
    assert (row.identifier, row.name, row.city) == ("990100002", "Example Hall", "Dallas, TX")


def test_unusable_lines_are_skipped_and_a_foreign_layout_is_refused():
    assert read(record("99010000", "SHORT EIN"), record("990100003", ""), "990100004,TOO,FEW") == []
    with pytest.raises(ValueError, match="not the EO BMF layout"):
        list(bmf.rows(io.StringIO("EIN|NAME\n990100001|Example\n")))


def test_a_local_copy_is_a_file_or_a_folder_of_files(tmp_path):
    one, two = tmp_path / "eo1.csv", tmp_path / "eo2.csv"
    one.write_text(file_text(record("990100001", "ONE", foundation="10")))
    two.write_text(file_text(record("990100002", "TWO")))
    (tmp_path / "notes.txt").write_text("not a csv")
    assert [row.identifier for row in US.fetch(str(one), "bmf")] == ["990100001"]
    assert [row.identifier for row in US.fetch(str(tmp_path), "bmf")] == ["990100001", "990100002"]


def test_the_download_reads_the_four_regional_files_over_https(monkeypatch):
    asked = []

    def get(url, timeout=120):
        asked.append(url)
        number = int(url.rsplit("eo", 1)[1][0])
        return io.BytesIO(file_text(record(f"99010000{number}", f"REGION {number}")).encode())

    monkeypatch.setattr(US, "get", get)
    rows = list(US.fetch(None, "bmf"))
    assert asked == [f"https://www.irs.gov/pub/irs-soi/eo{n}.csv" for n in (1, 2, 3, 4)]
    assert [row.identifier for row in rows] == [f"99010000{n}" for n in (1, 2, 3, 4)]


def test_the_two_us_lists_each_have_a_source_and_a_licence_line():
    assert [source.key for source in US.live_sources] == [
        "pub78",
        "bmf",
    ]  # the further lists (L7) are off
    assert str(US.source("bmf").name) == "IRS Exempt Organizations Business Master File"
    assert all("US federal publication" in source.licence for source in US.live_sources)
    with pytest.raises(KeyError):
        US.source("guidestar")  # never used (legal item 10)
