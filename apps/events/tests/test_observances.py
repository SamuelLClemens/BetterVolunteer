"""Observances (package D): each country reads only its own file, dates come from rules on any clock, every month of every year has an entry on both sites, and an entry without three sources is labelled estimated."""

import calendar
import json
from datetime import date

import pytest

from apps.events import observances

CODES = ("US", "IL")


@pytest.fixture
def clear():
    observances._file.cache_clear()
    observances._year.cache_clear()
    yield
    observances._file.cache_clear()
    observances._year.cache_clear()


def _write(folder, code, ident):
    own = folder / code.lower()
    own.mkdir(parents=True)
    entry = {
        "id": ident,
        "kind": "worldwide",
        "rule": {"kind": "fixed", "month": 3, "day": 8},
        "text": {"en": {"title": ident}},
        "sources": [],
        "estimated": {"reason": "test"},
    }
    (own / "observances.json").write_text(json.dumps({"entries": [entry]}), encoding="utf-8")


def _march(code, year=2031):
    return [
        item.id for item in observances.between(code, date(year, 3, 1), date(year, 3, 31), "en")
    ]


def test_each_country_reads_only_its_own_file(tmp_path, monkeypatch, clear):
    monkeypatch.setattr(observances, "FOLDER", tmp_path)
    _write(tmp_path, "US", "only-us")
    _write(tmp_path, "IL", "only-il")
    assert _march("US") == ["only-us"]
    assert _march("IL") == ["only-il"]


@pytest.mark.parametrize("kept, gone", [("US", "IL"), ("IL", "US")])
def test_a_missing_file_empties_only_that_country(tmp_path, monkeypatch, clear, kept, gone):
    monkeypatch.setattr(observances, "FOLDER", tmp_path)
    _write(tmp_path, kept, f"only-{kept.lower()}")
    assert _march(kept) == [f"only-{kept.lower()}"]
    assert _march(gone) == []  # no fallback to the other country or to a shared file
    assert observances.entries("") == [] and observances.entries(None) == []


def test_the_real_files_keep_the_two_countries_apart(clear):
    us = {entry["id"] for entry in observances.entries("US")}
    il = {entry["id"] for entry in observances.entries("IL")}
    assert "independence-day-us" in us or "independence-day" in us
    assert "yom-kippur" in il and "yom-kippur" not in us
    assert "thanksgiving" in us and "thanksgiving" not in il


@pytest.mark.parametrize("code", CODES)
def test_every_entry_is_complete(code, clear):
    for entry in observances.entries(code):
        assert entry["kind"] in observances.KINDS, entry["id"]
        assert entry["text"]["en"]["title"], entry["id"]
        if code == "IL":
            assert entry["text"]["he"]["title"], entry["id"]  # Hebrew for every Israeli entry
        assert all(url.startswith("https://") for url in entry["sources"]), entry["id"]
        if entry["estimated"]:
            assert entry["estimated"]["reason"], entry["id"]
            if code == "IL":
                assert entry["estimated"]["reason_he"], entry["id"]  # the reason in Hebrew too
        else:
            assert len(entry["sources"]) >= 3, entry["id"]  # three agreeing sources, or estimated


@pytest.mark.parametrize("code", CODES)
def test_no_month_is_empty_for_25_years(code, clear):
    empty = []
    for year in range(2026, 2051):
        for month in range(1, 13):
            last = date(year, month, calendar.monthrange(year, month)[1])
            if not observances.between(code, date(year, month, 1), last, "en"):
                empty.append(f"{year}-{month:02}")
    assert empty == []


HEBREW = {
    2027: {
        "pesach": date(2027, 4, 22),
        "yom-hashoah": date(2027, 5, 4),
        "yom-hazikaron": date(2027, 5, 11),
        "independence-day": date(2027, 5, 12),
        "purim": date(2027, 3, 23),  # 14 Adar II: 5787 is a leap year
        "rosh-hashanah": date(2027, 10, 2),
        "yom-kippur": date(2027, 10, 11),
        "hanukkah": date(2027, 12, 25),
    },
    2028: {
        "pesach": date(2028, 4, 11),
        "yom-hashoah": date(2028, 4, 24),  # 27 Nisan is a Sunday: moved to Monday
        "yom-hazikaron": date(2028, 5, 1),
        "independence-day": date(2028, 5, 2),  # 5 Iyar is a Monday: moved to Tuesday
        "purim": date(2028, 3, 12),
        "rosh-hashanah": date(2028, 9, 21),
        "yom-kippur": date(2028, 9, 30),
        "hanukkah": date(2028, 12, 13),
    },
}


@pytest.mark.parametrize("year", sorted(HEBREW))
def test_hebrew_dates_in_two_years(year, clear):
    found = {
        item.id: item.start
        for item in observances.between("IL", date(year, 1, 1), date(year, 12, 31), "en")
    }
    for ident, day in HEBREW[year].items():
        assert found[ident] == day, ident


def test_rules_by_weekday_in_two_years(clear):
    def first(code, ident, year):
        rows = observances.between(code, date(year, 1, 1), date(year, 12, 31), "en")
        return next(item.start for item in rows if item.id == ident)

    assert first("US", "thanksgiving", 2029) == date(2029, 11, 22)
    assert first("US", "thanksgiving", 2034) == date(2034, 11, 23)
    assert first("US", "memorial-day", 2029) == date(2029, 5, 28)  # the last Monday
    assert first("US", "giving-tuesday", 2034) == date(2034, 11, 28)


def test_text_follows_the_language_and_falls_back_to_english(clear):
    span = (date(2027, 10, 11), date(2027, 10, 11))
    hebrew = [i.title for i in observances.between("IL", *span, "he") if i.id == "yom-kippur"]
    english = [i.title for i in observances.between("IL", *span, "en") if i.id == "yom-kippur"]
    assert hebrew == ["יום כיפור"] and english == ["Yom Kippur"]
    us = observances.between("US", date(2027, 11, 25), date(2027, 11, 25), "he")
    assert [i.title for i in us if i.id == "thanksgiving"] != [
        "Thanksgiving Day"
    ]  # translated since BV-LANG4
    other = observances.between("US", date(2027, 11, 25), date(2027, 11, 25), "xx")
    assert [i.title for i in other if i.id == "thanksgiving"] == [
        "Thanksgiving Day"
    ]  # an unknown language falls back


def test_the_estimated_reason_follows_the_language(clear):
    span = (date(2027, 12, 5), date(2027, 12, 5))
    hebrew = [
        i.estimated
        for i in observances.between("IL", *span, "he")
        if i.id == "international-volunteer-day"
    ]
    english = [
        i.estimated
        for i in observances.between("IL", *span, "en")
        if i.id == "international-volunteer-day"
    ]
    assert hebrew[0].startswith("רק מקור") and english[0].startswith("Only one free source")


def test_a_span_is_listed_on_each_of_its_days(clear):
    days = observances.by_day("IL", date(2027, 4, 20), date(2027, 4, 30), "en")
    pesach = [day for day, items in days.items() if any(i.id == "pesach" for i in items)]
    assert pesach == [date(2027, 4, d) for d in range(22, 29)]


LANGUAGES = (
    "he",
    "ar",
    "ru",
    "es",
    "fr",
    "pt-br",
    "de",
    "zh-hans",
    "hi",
    "vi",
    "tl",
    "ko",
    "uk",
    "am",
)


def test_every_entry_has_a_title_summary_and_reason_in_all_14_languages():
    """BV-LANG4: a visitor in any live language sees no English holiday name, description or estimate note."""
    missing = []
    for code in CODES:
        for entry in observances.entries(code):
            summary = entry["text"]["en"].get("summary")
            reason = (entry.get("estimated") or {}).get("reason")
            for lang in LANGUAGES:
                text = entry["text"].get(lang) or {}
                if not text.get("title") or (summary and not text.get("summary")):
                    missing.append((code, entry["id"], lang))
                if reason and not entry["estimated"].get(f"reason_{lang}"):
                    missing.append((code, entry["id"], lang, "reason"))
    assert not missing, missing[:10]


def test_the_reader_takes_the_full_language_code_before_its_base():
    entry = {"text": {"en": {"title": "A"}, "pt": {"title": "B"}, "pt-br": {"title": "C"}}}
    assert observances._text(entry, "pt-br")["title"] == "C"
    assert observances._text(entry, "pt")["title"] == "B"
    assert observances._text(entry, "zh-hans")["title"] == "A"
