"""The thermometer: how far a member is from the next fruit, as numbers and as SVG geometry worked out here (the strict CSP allows no inline styles, so the vertical tube is drawn with SVG attributes and the compact bar with a <progress> element)."""

from dataclasses import dataclass
from math import ceil

# The vertical tube is drawn in a 48 x 200 box: a rounded tube standing on a round bulb.
VIEW_WIDTH, VIEW_HEIGHT = 48, 200
TUBE_X, TUBE_Y, TUBE_WIDTH, TUBE_HEIGHT, TUBE_RADIUS = 14, 4, 20, 172, 10
BULB_X, BULB_Y, BULB_RADIUS, BULB_FILL_RADIUS = 24, 176, 18, 13
FILL_X, FILL_WIDTH = 18, 12
FILL_TOP, FILL_BOTTOM = 12, BULB_Y  # the mercury rises from the bulb's centre to 100% at FILL_TOP
TICK_X1, TICK_X2 = 37, 43
TICKS = (25, 50, 75)


@dataclass(frozen=True)
class Tube:
    """Geometry of the vertical tube for one percentage, in the box above (the template writes each as an SVG attribute)."""

    fill_y: float
    fill_height: float
    ticks: tuple[float, ...]  # y of each tick mark
    width: int = VIEW_WIDTH
    height: int = VIEW_HEIGHT
    tube_x: int = TUBE_X
    tube_y: int = TUBE_Y
    tube_width: int = TUBE_WIDTH
    tube_height: int = TUBE_HEIGHT
    tube_radius: int = TUBE_RADIUS
    bulb_x: int = BULB_X
    bulb_y: int = BULB_Y
    bulb_radius: int = BULB_RADIUS
    bulb_fill_radius: int = BULB_FILL_RADIUS
    fill_x: int = FILL_X
    fill_width: int = FILL_WIDTH
    fill_radius: int = FILL_WIDTH // 2
    tick_x1: int = TICK_X1
    tick_x2: int = TICK_X2


@dataclass(frozen=True)
class Thermometer:
    """A member's distance to the next fruit; `next_number` is None at the top level."""

    level: int  # the level reached; 0 is a Better Volunteer with no fruit yet
    next_number: int | None
    next_fruit: str  # translated; "" at the top
    next_emoji: str
    hours_to_next: int  # whole hours, rounded up so "0 h" never shows while hours remain
    percent: int  # of the way from the level reached to the next one
    tube: Tube

    @property
    def at_top(self):
        return self.next_number is None

    @property
    def colour_level(self):
        """The level whose colour fills the thermometer: the fruit being climbed towards, or the top one."""
        return self.next_number or self.level


def tube_for(percent):
    """The fill's top edge for a percentage (0 shows only the bulb filled, 100 reaches the tube's top)."""
    percent = max(0, min(100, percent))
    fill_y = round(FILL_BOTTOM - (FILL_BOTTOM - FILL_TOP) * percent / 100, 1)
    ticks = tuple(round(FILL_BOTTOM - (FILL_BOTTOM - FILL_TOP) * tick / 100, 1) for tick in TICKS)
    return Tube(fill_y, round(FILL_BOTTOM - fill_y, 1), ticks)


def build(standing):
    """The thermometer for a `levels.services.Standing`."""
    upcoming = standing.next_level
    return Thermometer(
        level=standing.level.number,
        next_number=upcoming.number if upcoming else None,
        next_fruit=upcoming.fruit_name if upcoming else "",
        next_emoji=upcoming.emoji if upcoming else "",
        hours_to_next=ceil(standing.minutes_to_next / 60) if upcoming else 0,
        percent=standing.percent,
        tube=tube_for(standing.percent),
    )
