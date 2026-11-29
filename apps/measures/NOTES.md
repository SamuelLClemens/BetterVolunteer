# measures notes

## ME1 (staff measures page; branch `feat/me1-staff-measures`; no migration; switch OFF)

WHAT: `/<lang>/measures/` (`measures:staff`), one page for staff. For each country (US, IL; one country on a `BV_COUNTRY` instance) it shows one table: the measures down the side, grouped as section 13 groups them (North star, Supply, Find and show-up, Belonging and nonprofits, Businesses) and the pilot measures of `docs/VISION.md` section 14, and one column per confirmed launch metro (`launch_metros` in `data/supply.json`, in the owner's order). Each cell prints its figure, "Fewer than 10" (hidden), or "Not measured". Each row shows its DRAFT target beside the label, or "No DRAFT target in section 13 yet". At the foot the page names every measure with no stored data.

ACCESS: staff only. Anyone else, and staff too while `enabled` in `data/measures.json` is false, gets `Http404` (the same branded 404 as an unknown path; no redirect to log in, no 403). `noindex`, `never_cache`. Not in the menu, the sitemap or robots.txt. Path and name in `docs/SITEMAP.md`.

FLOOR (`rules.py`): `FLOOR = 10`, fixed in code. A count (people, days, nonprofits, opportunities, redemptions, sign-ups, spots, hours) under 10 is hidden. A share is hidden when its numerator or its denominator is under 10; it prints as a whole percent otherwise, so a share of 4% with both counts at 10 or more is printed (the floor applies to the counts behind a rate, as item 4 of the brief says). A median is hidden under 10 entries and prints as "under 24 hours" or "24 hours or more" (a band, never a median number). Targets and definitions are printed as section 13 and the owner's files write them, including small numbers such as "under 3 minutes", "under 2%" and "eight verified hours"; they are not figures from stored rows.

COUNTING (all from rows already stored; each query filters by country first):
- Metro of a figure: `places.py`, SU1's city rules (`apps/orgs/metros.py`). A volunteer day is in the metro of its city, else of its nonprofit's city or register city; a remote day is in no metro. A verified entry is placed by its day when it has one, else by its nonprofit. A member is placed by the city they gave (`User.city`, `User.country`), and only members who are not staff count.
- One reading of the clock (`windows.py`): the last full calendar month (by the day worked), the last 90 days (by the day worked, or by the moment a day ended or a card was scanned), the next N days of the metro window (`data/launch.json` `metro_window_days`), and the first-timers' cohort (first verified day 150 to 60 days ago). Dates are UTC (`TIME_ZONE`).
- North star: verified minutes (status `verified` only; pending, declined, withdrawn and corrected entries do not count), in whole hours, for the last full calendar month.
- Supply: days and ongoing roles of approved nonprofits that end after now and start within the window (the same rule as the SU1 metro report); nonprofits posting = distinct approved nonprofits among them.
- Show-up: sign-ups on published days that ended in the last 90 days; the numerator is the sign-ups whose person has a verified entry linked to that day.
- Spots filled: published days that ended in the last 90 days with a limit (the day's `capacity`, else the sum of its roles' `spots` when every role has one; a day with no limit is left out). Filled = sign-ups up to the limit.
- Second verified day: first-timers (first verified day of the country 60 to 150 days ago, in the metro of that day); numerator those with another verified day 1 to 60 days after it.
- Redemptions: card scans at the metro's businesses in the last full month; repeat rate: among members who scanned in the last 90 days, the share who scanned at least twice (both numerator and denominator are members).
- Claimed nonprofits: approved nonprofits now. Pledged businesses: pledges that have not ended, their business approved, now. Active members: members who gave the city and have 8 verified hours (`levels.ACTIVE_MINUTES`) in the 365-day window (`levels.window_start`), now.
- Hours verified automatically: verified entries of the last 90 days with an `auto_rule`, as a share of all verified entries of that period.
- Median verification time: verified entries of the last 90 days with a decision time; hours from `created_at` to `decided_at`.
- Fraud flags: entries of the last 90 days (any status) with a `flagged` trail step (a check-in rule, C7), as a share of all those entries.

NOT MEASURED (kind `absent`; the cell says "Not measured" and the basis says why):
- Median time to post: the moment a posting was started is not stored; only the save time (`Event.created_at`).
- Searches that end in a sign-up: Find keeps no record of a search (by design; no new tracking).
- Verified days with a connection or crew member: no record of who came to a day together; crews are SO1 and not built.
- Active members who claim or donate a benefit each month: `BenefitChoice` keeps only its last change (`updated_at`), not a monthly history.
- P1 and P2 members interviewed: interviews are not kept in the app.

SWITCH: `enabled` in `data/measures.json`, shipped OFF (no legal item; the owner decides when staff see the page). The targets are in the same file (DRAFT). A file that cannot be read means OFF.

OPEN QUESTIONS (owner items 138 to 142 in `docs/PLAN.md`): whether staff may see the page (138), the definitions above (139), the north star's target, which section 13 does not give (140), the connection measure (141) and the city as the basis of Active members (142).

MEASURED (local, 2026-11-17): `apps/measures/tests` 65 passed; the full suite 3510 passed, 4 skipped, 0 failed (`pytest -o addopts="--import-mode=importlib" -q`, 227 s); `scripts/check.py` all checks passed; `ruff check .` and `ruff format --check .` clean. Screenshots of the page in a scratch copy with the switch ON and seeded synthetic data: 375 and 1280 px, English and Hebrew, no sideways scroll (`scripts/shot.py`).

KNOWN LIMITS: one or a few queries per measure and per country, read once per request; the second-day and active-member queries pass user ids as a list (fine at pilot size; a join or a cached figure is the next step at scale). Metro names are the English names of `data/metros.json` (Hebrew names are not in the file). The SU1 metro report (`/admin/waitlist/entry/metros/`) still prints small counts of nonprofits, claims, enriched pages and opportunities; it is outside ME1 and was not changed.

TESTS: `tests/test_access.py` (visitor, member, Hebrew address, switch off, sitemap and robots), `tests/test_page.py` (every measure a row for each launch metro, "Not measured" everywhere it applies, names listed, targets printed, a country with no metro has no table), `tests/test_suppression.py` (the floor on the rules, and a sweep of 25 random page states), `tests/test_figures.py` (counts from seeded rows: last full month, verified only, metro rules, remote days, countries never add up, each share).

## DN1 (Impact and Donate page; branch `feat/dn1`; no migration; the page is open, the Donate button OFF)

WHAT: `/<lang>/impact/` (`measures:impact`), public, linked from the footer and the Donate page, in the sitemap. It prints the totals of the visitor's own country (`markets.of(request)`; one country per instance under `BV_COUNTRY`; the two countries are never added): Verified volunteer hours (with "N of them in the last full month" beneath when that count prints), Volunteer days done, Nonprofits, Active members, Benefits members have used, Benefits donated to the Community Pool and Value of the time given. Then how it works, partners (counts of nonprofits and pledged businesses, no names: item 274) and the Donate card.

SAME FUNCTIONS AS THE STAFF PAGE (`totals.py`): hours are `hours.north_star` over a window widened to every month (`windows.Windows` with `month_start` 2000-01-01); the month figure is the staff north star itself; nonprofits, members and businesses are `people.claimed_nonprofits`, `active_members` and `pledged_businesses`. Each is the sum of the staff figure over every key, so a place outside every launch metro and a remote day count here although the staff table lists only the confirmed metros. The test (`tests/test_impact.py`) asserts each total equals that sum from `figures.for_country`. Not in the staff measures, counted in `totals.py` from stored rows: days (published days with at least one verified entry), benefits used (`Reservation` states claimed and redeemed, by the business's country) and benefits donated (donated, passed, lapsed). No `Measure` row was added to `catalogue.py`, so the staff page is unchanged.

FLOOR (`impact.py`, `rules.FLOOR`): a count under 10 reads "Fewer than 10". The value of time is hours (whole, so the same 10-hour floor) times `hourly_value[country]`; it reads "Fewer than 10" while the hours do, and "No rate set yet" while no rate is set, so a printed value can never reveal hidden hours. No partner names are printed, so a short list can never show a hidden count.

SWITCH AND DATA (`data/impact.json`, DRAFT, `impact_config.py`): `donate_enabled` false; `donate_url` empty; `hourly_value` null for US and IL (no rate is invented: owner item 270); `cache_seconds` 600 (the page keeps whole-number totals in the default cache so a public page does not scan every hour row on each visit; the floor is applied after the cache). The button shows only when the switch is on and `donate_url` starts with `https://`; a file that cannot be read means off. The page has no form, card or bank field; its fine print repeats the Donate page's (no promise about tax treatment, no tax receipt) and says money is not taken yet (switch off) or only through the button (on). Legal item 153 asks the donation question; owner and legal items 270 to 277 in `docs/PLAN.md`.

SANDBOX: `apps/sandbox/seeds/s89_impact.py` adds ten past volunteer days of Harvest Table Food Bank with one 20-minute verified entry each from Gus, so days prints (10) while the other small totals stay hidden. No switch is forced on: nothing is behind the button. Test list: `docs/TESTING.md` (Impact and Donate page).

KNOWN LIMITS: the totals are counted in Python over all verified rows of a country (the staff page does the same per month); at pilot size that is fine, the cache keeps it to one count per ten minutes per country, and a SQL sum is the next step at scale. A cached total can lag a new verification by up to ten minutes. "Active members" needs a city given, as on the staff page.

TESTS: `tests/test_impact.py` (open page, totals equal the staff figures summed, all time versus last month, unverified and other-country rows, days, benefits, the floor at 9 and 10 hours, the value of time hidden with its hours, no rate, one country per visitor, a random sweep, partner counts and no names, the button off by default and its three conditions, the unreadable file), `apps/sandbox/tests/test_seed_dn1.py`.
