# Get help (NP3): notes for the next slices

Built 2026-11-25 on `feat/np3` (Sonnet, chosen by the owner through AskUserQuestion before any read), both parts OFF in `data/gethelp.json`: `services_enabled` and `search_enabled` (the search needs both). Legal item 91 (a) and (b) were already in `docs/PLAN.md`; this slice adds items 182 to 186 (legal) and 187 and 188 (owner questions). The owner pushes and merges.

## What it does
- A nonprofit's owners and admins list services at `/o/<org>/manage/help/` (`manageviews.py`, rules in `services.py`: at most `max_services`, plain text, a way to reach the nonprofit, keys from the lists, no street address asked for). The whole team reads the list; coordinators and staff cannot change it (item 187).
- Every listing, on the nonprofit's page and in the search, shows its words under one line: "Listed by the nonprofit, not checked by Better Volunteer." or, for a row staff copy from public sources in the admin, "From the nonprofit's public sources, not checked by Better Volunteer." with a Source link (`listing._marking`). A row staff copied becomes the nonprofit's own words when the nonprofit saves a change (`services.change`). Each listing shows the day it was last changed and, after `stale_days`, "Not updated for a long time. Check before you go."
- `/get-help/` (`views.search_page`): the country's crisis lines first in every state (`_crisis.html`), a link for each need, a link for each area that has a match (launch metros with counts; the chosen one stays even with 0, so All areas is one tap away), language and accessibility in a small form, results grouped by area. A nonprofit in no listed metro goes under "Other places". Only visible services of approved nonprofits of the visitor's country show (M1); a country with no crisis lines has no search (404).
- The footer link, the dashboard link and the stylesheet of the page section come from `templatetags/gethelp.py`; core and orgs templates carry one line each.

## Privacy: what is proven and what is not
- Proven by `tests/test_privacy.py`: a signed-out search runs only SELECT statements, sets no cookie (no session, no CSRF cookie), is not in `analytics.COUNTED` and loads no counter script even with the counter running, sends `Cache-Control: no-store`, `X-Robots-Tag: noindex` and `Referrer-Policy: no-referrer`; outbound links carry `noreferrer`.
- Not in the app's hands: the host's request log (Cloud Run) keeps the address of a page with its query string, which names the need (item 185 (b); the cure is a form that posts). The application logs no choice.

## Decisions taken without asking (the conventional option, each a numbered item in `docs/PLAN.md`)
- GET addresses carry the choices (links work without JavaScript and can be shared). No quick-exit button. Footer link only, no menu item. Owners and admins edit; 15 services at most. Listings older than a year stay listed with a note.
- The area filter runs in Python after a database read of at most `search.READ_CAP` (2000) rows for one country and need, as the BZ1 directory does; move it into the database before a country holds thousands of listings.
- Services belong to approved nonprofits only (a business, a pending or closed nonprofit never shows); the model carries no country, so no CS1 probe is needed (the country is the nonprofit's).

## Traps met
- The American sandbox nonprofits are in Austin, which is in no listed metro (`data/metros.json`): the seed adds Brooklyn Neighbors Pantry (owner Rosa, supporting cast) so an area shows. A real Austin metro is the owner's call (SU1's file).
- The test settings read `data/gethelp.json` unforced: tests set switches with the cumulative `help_switch` fixture (`tests/conftest.py`), the seed test with `replace(config.settings(), ...)`.
- Data-file strings (`label`, `name` of `data/gethelp.json`) are extracted by `i18n.py extract gethelp`; the page translates them in Python with `gettext(label)`, never `{% translate variable %}`. All 132 strings await a sweep (Hebrew first: the Israeli crisis line shows English text beside right-to-left layout until then).
- A helper parameter named like an imported fixture (`org`) trips ruff F811: the fixture helper takes `nonprofit`.
- `.section + .section` removes the top padding and `padding` on a `.section` removes its side gutter: the crisis box sits in an inner `div`. A `<summary>` with `display: flex` loses its marker. `.btn` alone has no background (a `<button>` shows the browser's grey): use `btn btn-ghost`.
- `apps/events/tests/test_calendar_filters.py` put its days on the 25th of the month, so eight tests failed from the 25th on (reproduced on origin/main fe552f4); its own commit pins the clock to the 10th.

## Not built from it
A quick-exit button (item 184 (b)); a form that posts (185 (b)); reading services from public sources automatically (R3's programs are free text with no need); a visitor's report of a wrong listing; a map; a menu item; distance search (areas are metros).

## Numbers
132 tests in `apps/gethelp/tests` and 8 in `apps/sandbox/tests/test_seed_np3.py`. Whole suite on SQLite: 4,665 passed, 9 skipped, 0 failed in 340 s (the first run, before the calendar pin, had the 8 date failures above). On a local PostgreSQL 16.2 (pgserver, the recipe of `bv-l7-local-postgres-and-registry`) the new tests, the seed test and `apps/orgs/tests/test_pages.py` pass (149); the whole suite there was not run.
