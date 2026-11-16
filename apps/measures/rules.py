"""How each figure reads on the page: no count under ten is printed, a share is hidden when its numerator or its denominator is under ten, a median is hidden under ten entries, and a measure without stored data reads "Not measured"."""

from dataclasses import dataclass

from django.utils.translation import gettext, gettext_lazy

FLOOR = 10  # a count under this is never printed; fixed here, so no data file can lower it
HIDDEN = gettext_lazy("Fewer than 10")
NOT_MEASURED = gettext_lazy("Not measured")
NO_TARGET = gettext_lazy("No DRAFT target in section 13 yet")


@dataclass(frozen=True)
class Ratio:
    """A share of two counts: the numerator and the denominator are each counted, and the floor applies to both."""

    numerator: int
    denominator: int


@dataclass(frozen=True)
class Median:
    """The median of hours over `sample` entries; `hours` is None when there are no entries."""

    hours: float | None
    sample: int


@dataclass(frozen=True)
class Cell:
    """What one table cell prints, and its state: "value", "hidden" (under the floor) or "absent" (not measured)."""

    text: object
    state: str


def count(value):
    if value < FLOOR:
        return Cell(HIDDEN, "hidden")
    return Cell(str(value), "value")


def hours(minutes):
    """Whole verified hours: the floor applies to the hours printed."""
    return count(minutes // 60)


def share(ratio):
    if ratio.numerator < FLOOR or ratio.denominator < FLOOR:
        return Cell(HIDDEN, "hidden")
    return Cell(f"{round(100 * ratio.numerator / ratio.denominator)}%", "value")


def median(value, under):
    """The median only as under or not under the target `under` (hours); hidden under the floor."""
    if value.sample < FLOOR or value.hours is None:
        return Cell(HIDDEN, "hidden")
    if value.hours < under:
        return Cell(gettext("under {hours} hours").format(hours=under), "value")
    return Cell(gettext("{hours} hours or more").format(hours=under), "value")


def absent():
    return Cell(NOT_MEASURED, "absent")
