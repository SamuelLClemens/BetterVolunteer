"""Public pages that wait for the owner's data and legal sign-off (slice L6b): About, Terms, Accessibility, Contact and the full privacy notice. Each reads data/about.json or data/legal.json and exists only while its switch is on AND its data is complete; otherwise its page answers 404 and it is in no menu, footer link or sitemap. Nothing here writes wording: the words come from the files."""

import json
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent.parent / "data"
ABOUT = DATA / "about.json"
LEGAL = DATA / "legal.json"
NAMES = ("about", "contact", "terms", "privacy", "accessibility")
HIDDEN = (
    "about",
    "contact",
    "terms",
    "accessibility",
)  # a 404 until open; the privacy page is live and only grows


@dataclass(frozen=True)
class Section:
    heading: str
    body: tuple[str, ...]


@dataclass(frozen=True)
class Person:
    name: str
    role: str


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@cache
def _about():
    return _read(ABOUT)


@cache
def _legal():
    return _read(LEGAL)


def _line(texts, code):
    """One line in the page's language, English when that language has none."""
    if not isinstance(texts, dict) or not texts.get("en"):
        return ""
    return texts.get(code) or texts["en"]


def _entry(name):
    return _about()[name] if name in ("about", "contact") else _legal()[name]


def _date_ok(value):
    try:
        date.fromisoformat(value)
    except (TypeError, ValueError):
        return False
    return True


def complete(name):
    """Whether the entry holds everything its page needs; a page with its switch on but this false stays hidden."""
    entry = _entry(name)
    if name == "about":
        people = entry["people"]
        return bool(
            entry["mission"].get("en")
            and people
            and all(person.get("name") and person.get("role", {}).get("en") for person in people)
        )
    if name == "contact":
        return "@" in entry["address"] and bool(entry["address"].strip())
    return bool(
        entry["version"]
        and entry["approved_by"]
        and _date_ok(entry["approved_on"])
        and entry["sections"]
        and all(
            s["heading"].get("en") and s["body"] and all(p.get("en") for p in s["body"])
            for s in entry["sections"]
        )
    )


def is_open(name):
    """True when the switch is on and the data is complete."""
    return bool(_entry(name)["enabled"]) and complete(name)


def open_pages():
    """The names of the pages that exist now (the footer and the sitemap read this)."""
    return {name for name in NAMES if is_open(name)}


def sections(name, code):
    return [
        Section(
            _line(section["heading"], code),
            tuple(_line(paragraph, code) for paragraph in section["body"]),
        )
        for section in _legal()[name]["sections"]
    ]


def legal(name, code):
    """The approved text of a legal page: its version, the date and body sections."""
    entry = _legal()[name]
    return {
        "version": entry["version"],
        "approved_on": date.fromisoformat(entry["approved_on"]),
        "sections": sections(name, code),
    }


def about(code):
    entry = _about()["about"]
    return {
        "mission": _line(entry["mission"], code),
        "people": [Person(p["name"], _line(p["role"], code)) for p in entry["people"]],
        "entity": entry["entity"],
    }


def contact():
    entry = _about()["contact"]
    return {"address": entry["address"], "form": bool(entry["form"])}
