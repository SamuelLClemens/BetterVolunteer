"""The thermometer: whole hours to the next fruit (rounded up), the percentage, the tube's geometry inside its box, and markup that carries no inline style."""

import pytest
from django.template import Context, Template

from apps.levels import services as levels
from apps.profiles import thermometer


def standing(hours, extra_minutes=0):
    return levels.standing_for(hours * 60 + extra_minutes)


def test_a_new_member_climbs_towards_apple_at_eight_hours():
    t = thermometer.build(standing(0))
    assert (t.level, t.next_number, t.next_fruit, t.hours_to_next, t.percent) == (
        0,
        1,
        "Apple",
        8,
        0,
    )
    assert t.colour_level == 1 and not t.at_top


def test_the_hours_to_go_round_up_so_zero_never_shows_while_time_remains():
    t = thermometer.build(standing(7, 30))
    assert t.hours_to_next == 1
    assert thermometer.build(standing(4)).hours_to_next == 4


def test_the_top_level_is_full_with_no_hours_to_go():
    t = thermometer.build(standing(2080))
    assert t.at_top and t.hours_to_next == 0 and t.percent == 100 and t.colour_level == 30
    assert t.tube.fill_y == thermometer.FILL_TOP


@pytest.mark.parametrize("percent", [0, 1, 37, 50, 99, 100])
def test_the_fill_stays_inside_the_tube(percent):
    tube = thermometer.tube_for(percent)
    assert thermometer.FILL_TOP <= tube.fill_y <= thermometer.FILL_BOTTOM
    assert tube.fill_y + tube.fill_height == thermometer.FILL_BOTTOM
    assert all(0 < y < thermometer.VIEW_HEIGHT for y in tube.ticks)


def test_the_fill_rises_with_the_percentage_and_the_ticks_run_bottom_to_top():
    low, high = thermometer.tube_for(20), thermometer.tube_for(80)
    assert high.fill_y < low.fill_y and low.ticks == tuple(sorted(low.ticks, reverse=True))
    assert thermometer.tube_for(-5) == thermometer.tube_for(0)
    assert thermometer.tube_for(250) == thermometer.tube_for(100)


def render(tag, s):
    return Template("{% load profiles %}{% " + tag + " s %}").render(Context({"s": s}))


def test_the_compact_bar_is_a_progress_element_with_the_hours_to_go_and_no_inline_style():
    html = render("thermo_bar", standing(4))
    assert '<progress class="thermo" max="100" value="50"' in html
    assert "<bdi>4 h to Apple</bdi>" in html and "level-1" in html
    assert "style=" not in html and "<script" not in html


def test_the_tube_is_an_svg_whose_geometry_comes_from_python_attributes():
    html = render("thermo_tube", standing(4))
    assert 'viewBox="0 0 48 200"' in html and 'role="img"' in html
    assert f'y="{thermometer.tube_for(50).fill_y}"' in html
    assert "<bdi>4 h to Apple</bdi>" in html and "style=" not in html and "<script" not in html


def test_both_say_so_at_the_top_level():
    assert "Top fruit reached" in render("thermo_bar", standing(2080))
    assert "Top fruit reached" in render("thermo_tube", standing(2080))
