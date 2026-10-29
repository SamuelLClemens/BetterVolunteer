"""The thermometer: whole hours to the next fruit (rounded up), the percentage, and markup for the compact and wide bars that is accessible, never leans on colour alone and carries no inline style."""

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


def render(tag, s):
    return Template("{% load profiles %}{% " + tag + " s %}").render(Context({"s": s}))


def test_the_compact_bar_is_a_progress_element_with_the_hours_to_go_and_no_inline_style():
    html = render("thermo_bar", standing(4))
    assert '<progress class="thermo" max="100" value="50"' in html
    assert "<bdi>4 h to Apple</bdi>" in html and "level-1" in html
    assert "style=" not in html and "<script" not in html


def test_the_wide_bar_is_a_named_progress_element_whose_value_is_said_in_words():
    html = render("thermo_wide", standing(4))
    assert '<progress class="thermo" max="100" value="50"' in html
    assert 'aria-label="Progress to the next fruit"' in html
    assert 'aria-valuetext="4 h to Apple"' in html
    assert "<bdi>4 h to Apple</bdi>" in html and "Next: level 1" in html
    assert 'class="thermo-wide level-1"' in html and "<svg" not in html
    assert "style=" not in html and "<script" not in html


def test_the_wide_bar_holds_the_whole_fill_and_thanks_the_member_at_the_top_level():
    html = render("thermo_wide", standing(2080))
    assert 'value="100"' in html and 'aria-valuetext="Top fruit reached"' in html
    assert "Top fruit reached" in html and "Thank you for every hour." in html


def test_the_compact_bar_says_so_at_the_top_level():
    assert "Top fruit reached" in render("thermo_bar", standing(2080))
