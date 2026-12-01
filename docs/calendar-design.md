# Full calendars for Israel and the United States (package D)

Design note written before the code. The owner's requirement: "a full calendar in both the israel and usa site". Binding decisions: the two sites share nothing; a worldwide day may appear on both sites, each time from that site's own data file.

## Where it stood (measured on 2026-12-01)
- USA: 5 entries in the next 12 months, 8 months empty. Israel: 2 entries, 10 months empty.
- The Calendar menu item for visitors carried `gate="days"` (`apps/core/nav.py`), the launch gate that opens only when a market has 5 upcoming volunteer days (`explore_min_days` in `data/launch.json`, DRAFT). That number is not a switch in `docs/SWITCHES.md` and no legal item names it: plain code hides the item. Members already see it.
- `mine=1` in the Month view (`apps/nearme/find/month.py`) listed a member's sign-ups in every country. Under "share nothing" the US site must never show an Israeli day, so Mine is now narrowed to the visitor's market. The old test that pinned the cross-country behaviour (docs/LAUNCH.md D1) is inverted.

## 1. Observances, one file per country
- `data/countries/us/observances.json` and `data/countries/il/observances.json`. There is no shared `data/observances.json`, and the reader (`apps/events/observances.py`) never falls back: a country without its file gets no entries. Tests prove the US file never reaches Israel and the reverse, and that removing one file empties only that country.
- `data/national-days.json` (R1a, legal item 59) stays as it is: Quests and Other opportunities read it.
- Entry fields: `id`, `kind` (`public_holiday`, `national_day`, `volunteering`, `worldwide`), `rule`, `days` (length), `text` (`en`, plus `he` for every Israeli entry: `title`, `summary`), `link`, `sources` (URLs), `estimated` (false, or `{"reason": ...}`).

## 2. Dates by rule, computed when asked
- `fixed` {month, day}; `nth_weekday` {month, weekday (Monday 0), n (-1 is the last), plus_days}; `month` {month} for a whole month; `hebrew` {month, day, move}; `dates` [ISO days] for days an organiser sets each year.
- Hebrew dates use `apps/core/hebcal.py` (pure Python, Dershowitz and Reingold, already reviewed for the rest days). Adar in a leap year is Adar II. Moves: `independence` (5 Iyar: Friday or Saturday to Thursday, Monday to Tuesday), `memorial` (the day before the moved Independence Day), `shoah` (27 Nisan: Friday to Thursday, Sunday to Monday), `av9` (9 Av on Saturday to Sunday), `sigd` (29 Cheshvan on Saturday to Thursday).
- Dates are computed per country and Gregorian year and kept in memory. No network call at run time and nothing stored, so any future clock gives the next 12 months. A test sweeps 25 years and finds no empty month in any 12-month window, for both countries; page tests freeze the clock in two different years.

## 3. Sources and the estimated label
- Every entry lists its sources. An entry without three agreeing free sources carries `estimated` with the reason, and the page shows "Estimated date" with that reason. Days set by an organiser each year (Good Deeds Day, National Volunteer Week) are always estimated.

## 4. The month page
- The grid keeps its counts of volunteer days; observances are a separate field on each cell (`Cell.observances`): a short name under the number, also read out by screen readers. They never change a cell's count or the month total.
- Under the grid, "This month" lists each observance: name, kind, dates, summary, source link, the "Estimated date" label, and "Days near this date": a link to the Find list three days either side, shown only when the month already holds open volunteer days of that market near it (the rows the page fetched anyway; no new query, no points or rewards).
- "Entries per month" means observances whose span touches the month.

## 5. Subscribe feed per country
- `/<lang>/calendar/us.ics` and `/<lang>/calendar/il.ics`: that country's observances for the next 12 months as all-day events, plus its upcoming public volunteer days (published, approved nonprofit, the market's own, at most 200), each with its title, dates, city and page address. No organiser contact, no private site address, no personal data, no per-user token. A personal feed is a later owner decision.
- In instance mode (`BV_COUNTRY`) the other country's feed answers 404. Folding keeps UTF-8 characters whole; a test parses the response.

## 6. Menu
- New gate `Gates.calendar`: open when the market has observances or enough days. Only the Calendar line of `nav.py` changes. Explore keeps the `days` gate.

## 7. Text
- English for US entries, Hebrew and English for Israeli entries (the page picks Hebrew under `/he/`). New labels are translated into Hebrew through `scripts/i18n.py`. `/he/` stays noindex; `apps/core/seo.py` is not changed.

## Not in this package
- The country switch, the sitemap, the hours digest and its feed (packages A and E). The sitemap also reads the launch gates; it is untouched here.
- Personal subscribe feeds, reminders, and any reward tied to an observance.
