"""BV-FIND3: on a phone the tabs of Find keep to one row that may scroll sideways, so the first result stands higher; every tab stays a full tap target."""

from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "static/find/folds.css").read_text()


def rule(selector, text):
    return text.split(selector + " {")[1].split("}")[0]


def test_the_tabs_keep_to_one_row_on_a_phone_only():
    before, phone = CSS.split("@media (max-width: 767px)")
    assert ".find-tabs" not in before
    tabs = rule(".find-tabs", phone)
    assert "flex-wrap: nowrap" in tabs and "overflow-x: auto" in tabs
    assert "padding: var(--s-1)" in tabs  # room for the focus ring inside the scrolling row


def test_a_tab_keeps_its_size_and_its_words_on_one_line():
    tab = rule(".find-tabs a", CSS)
    assert "flex: none" in tab and "white-space: nowrap" in tab
    assert "block-size" not in tab  # the 44 px of calendar.css stays


def test_the_page_loads_the_phone_rules_after_the_find_rules_and_the_tab_script():
    page = (Path(__file__).resolve().parents[1] / "templates/find/index.html").read_text()
    assert page.index("find/find.css") < page.index("find/folds.css")
    assert (
        "find/tabs.js" in page
    )  # brings a half hidden tab into view; Chrome does not do it on focus
