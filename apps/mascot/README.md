# mascot

The guide character as a replaceable kit (TR2, `docs/MASTER-PLAN.md` section 22). The owner's decision of 2026-11-24 (`docs/PLAN.md` item 88): the logo figure is the guide, named Better Volunteer, and another can replace it easily.

- Pictures: `static/brand/mascot/` (four poses, each drawn facing right and again facing left for right-to-left pages).
- Data: `data/mascot.json`: `enabled` (the switch), `name`, and per pose `file`, an optional `rtl` file, optional `width` and `height`, `alt` and `credit`. The name and each alt label are translated; `%(name)s` in an alt text stands for the name.
- Place a pose on a page only with `{% load mascot %}{% mascot "wave" %}` (a second argument sets the size: `"sm"`, `"md"` or `"lg"`). The tag draws one `<img>` with its alt text, or nothing while the kit is off or lacks the pose.
- Israel-facing globe (IL globe, switch `il_globe.enabled`, OFF): on the Israeli instance only, each pose has an `il` file pair and `il_globe.mark` names the header logo mark; `scripts/make_il_globe.py` draws them (`NOTES.md`).
- Drawing: `scripts/make_mascot.py` redraws the four poses from the B1 vector (for example with another globe: `--source`); an illustrator may replace the pictures by hand instead.
- Code: `kit.py` reads the data and builds the file address (the only place a file name is used); `templatetags/mascot.py` is the tag; `static/mascot/mascot.css` sizes, mirrors and floats the picture (it floats only when the visitor has not asked for less motion).

## Replace the character
1. Put the new pictures in `static/brand/mascot/` and delete the old ones (a test fails on a file the data does not name).
2. Rewrite `data/mascot.json`: name, the poses the templates use (`wave`, `cheer`, `think`, `point`), files, alt text, credits.
3. Run `uv run pytest apps/mascot`. No template changes.

A country may carry its own pictures and data: `data/countries/il/mascot.json` is read first on the Israeli instance (`apps/core/data.py`).

## Tests
`apps/mascot/tests/`: the shipped kit (`test_kit.py`), direction and motion (`test_direction_motion.py`) and `test_replaceable.py`: a replacement changes every page, no template or style sheet names a file, and every template that places a pose is listed and proved.

Notes for the next slice: `NOTES.md`.
