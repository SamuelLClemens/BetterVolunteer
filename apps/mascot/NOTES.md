# apps/mascot notes: what earlier slices left for the next one

## Shipped
- TR2 (build, 2026-11-24): the kit (`static/brand/mascot/`, `data/mascot.json`, `kit.py`, the tag `{% mascot %}`), the first four poses (wave, cheer, think, point), alt text in every language (Hebrew filled, the other eight wait for the translation sweep: `i18n.py todo --feature mascot`), the mirror for right-to-left pages, motion only when the visitor has not asked for less, the switch `enabled` (ON by the owner's decision of 2026-11-24, item 88; `docs/SWITCHES.md`), tests, and one sandbox person (Finn Fresh).
- Placed in: the 404 page (think), the welcome card of a brand-new member (wave), the level-up banner on the member home and the level-up page (cheer), Find with no result and My hours before the first entry (point), and the style guide (all four poses in all four modes).

## Decisions
- Name: Better Volunteer (the owner, 2026-11-24: the superhero everyone can be when they volunteer). It is the name of the service too, and it sits only in `data/mascot.json`; the Hebrew pages show the Hebrew brand name through the same translation.
- Poses are drawn from the B1 vector: the globe and the cape are the shapes of `static/brand/logo-b1-smooth.svg` (the smoothed redraw of `logo-b1.svg`; the traced file has stair-steps that show at a large size), the figure is redrawn upright with the BV monogram on the chest, a white edge so it reads on dark and light backgrounds, and a transparent background. The logo itself is untouched (brand rule in `CLAUDE.md`).
- The pictures are made by `scripts/make_mascot.py` (`uv run python scripts/make_mascot.py` rewrites `static/brand/mascot/` identically; `--source` takes another vector for the globe and cape). The kit never depends on it: a hand-drawn replacement needs no script and no test is tied to its output.
- Each pose has a left-facing file (`*-rtl.svg`) besides the right-facing one. A plain mirror would flip the Americas on the globe and the letters BV, so the left-facing files turn the body and cape and place the globe and the monogram again unflipped. A kit without `rtl` files still works: the tag adds `mascot--flip` and the style sheet mirrors the picture.
- The float uses `translate`, not `transform`, so the mirror survives it, and sits inside `prefers-reduced-motion: no-preference`: with the setting on nothing moves (measured in headless Chrome: 0.00 px against 5.90 px).
- A file missing from the production static manifest shows nothing instead of a 500 (`kit.pose` catches the `ValueError`).

## How a later slice places the guide
1. `{% load mascot %}` and `{% mascot "think" "sm" %}` in the template (sizes `sm`, `md`, `lg`); where an icon stood before, `{% mascot "point" "sm" as guide %}{% if guide %}{{ guide }}{% else %}...icon...{% endif %}` keeps the icon while the kit is off.
2. Add the template and the page that shows it to `PLACED` and `pages()` in `apps/mascot/tests/test_replaceable.py`; the test fails until you do.
3. A new pose: add the pictures (both directions), an entry in `data/mascot.json`, then `i18n.py extract mascot` and the Hebrew words.

## Israel-facing globe (IL globe, built OFF)
- `il_globe` in `data/mascot.json`: `enabled` (false), `mark` and, per pose, `il.file` and `il.rtl`. `kit.il_globe()` is true only when the switch is on and `BV_COUNTRY` is `IL`; then `kit.pose()` names the `il` pictures (same alt text, same credit) and the tag `{% brand_mark default %}` (one line in `_header.html`) names `mark-il.svg` instead of the interim logo PNG. Off, or on the US site, every address is today's.
- Pictures: `scripts/make_il_globe.py` writes `<pose>-il.svg`, `<pose>-il-rtl.svg` and `mark-il.svg` (`uv run python scripts/make_il_globe.py`; deterministic, a test compares the folder with a fresh drawing). The globe is the B1 globe's own frame and colours, turned to 29 N, 33 E: Europe, Africa, the Middle East, land and sea only, no borders and no text.
- Israel has no marker or outline: at head size it is 1 to 3 px, the shore where the Mediterranean, Sinai and the Red Sea meet, in the middle of the globe.
- Land source: Natural Earth 1:50m land (naturalearthdata.com), public domain; a compact cut is kept in `scripts/il_globe_coast.json` (about 78 KB, 159 shores), which records the source. `--rebuild-coast ne_50m_land.geojson` rebuilds it from the original file; the drawing needs only the cut.
- The header mark is the small B1 logo (smooth vector, no letters) with only its globe replaced, so with the switch ON the header image is that SVG, not the interim PNG (`logo-interim-96.png`; the PNG is also on the offline list in `apps/core/installable.py`, the SVG is not).
- Pictures at 375 px, switch OFF (Americas) above, switch ON (Israeli instance) below: `apps/mascot/screens/il-globe-375.png` (the real files in a 375 px page; header mark at 40 px).

## Open
- The globe on the Israeli site (`docs/MASTER-PLAN.md` section 15, item 2): built OFF as the IL globe (below); the owner decides with `docs/PLAN.md` item 440.
- More poses and places: only two of the 35 empty states show the guide, the About explainer (TR3, built OFF in `apps/pages/NOTES.md`) uses all four poses, the first steps page (`/quests/`) has none yet. A shared empty-state include would put the guide in all of them at once.
- An illustrator can redraw the four poses into the same kit; the credit lines in the data say where the first drawings came from (legal item 20 in `docs/PLAN.md` is about that figure and stays with counsel).
- The sandbox runs with `DEBUG` on, so `/en/no-such-page/` shows Django's technical 404 there; the branded page is proved by tests and was seen at 375 px on a second sandbox server with `DEBUG` off (a settings module that imports `config.settings.sandbox` and sets `DEBUG = False`, served with `runserver --insecure`).

## Traps met
- `.claude/worktrees/` is inside the repository path of a worktree: a test that skips `/.claude/` must judge the path inside the repository, or it skips everything (`sources()` in `test_replaceable.py`).
- A request leaves its language active: the mascot tests import the `english` reset fixture through `apps/home/tests/conftest.py`, or `reverse()` returns `/he/...` after a Hebrew request.
- The `org` fixture needs `owner`, `admin_user` and `coordinator` in the same conftest namespace.
- `scripts/i18n.py` reads data-file texts only from the keys `label`, `name` and `fruit`: the alt text sits in `{"alt": {"label": "..."}}`.
