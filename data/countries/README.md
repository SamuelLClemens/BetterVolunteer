# Per-country data files (slices CS1 and CS4)

`apps/core/data.py` reads `data/countries/<cc>/<file>.json` (lower-case country code) before `data/<file>.json`. With `BV_COUNTRY` set to `US` or `IL` a name with no code reads that country's file; a code named in the call (`data.load("market", "IL")`) is read whichever country the deploy serves, which is how the two-market site (`BV_COUNTRY` unset) and an instance read the same files. A file that is absent here falls back to the shared one.

- `market.json`: the languages the country's site offers (default first), its own address, the product's name there, and for Israel `default_may_be_draft` (Hebrew first while it is a draft). `data/markets.json` only lists the markets, their order, the default and the cookie's lifetime.
- `country.json`: the unit of distances and the radii a search offers, the first day of the week and the weekend, the time zones a nonprofit picks from (the first is the default).
- `holidays.json` (Israel only): the days of rest, made by `scripts/make_holidays.py` from the Hebrew calendar; run it once a year. A country without the file has no "Not on Shabbat or holidays" choice in Find.

Readers: `apps/core/markets.py`, `country.py`. The other feature files (national days, external links, launch numbers, legal texts, places, register lists) are still shared. Plan: `docs/MASTER-PLAN.md` 6.2.
