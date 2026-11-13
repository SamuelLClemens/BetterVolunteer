# Per-country data files (slice CS1)

With `BV_COUNTRY` set to `US` or `IL`, `apps/core/data.py` reads `data/countries/<cc>/<file>.json` (lower-case country code, for example `data/countries/il/markets.json`) before `data/<file>.json`. A file that is absent here falls back to the shared one, so a country only adds the files it changes. With `BV_COUNTRY` unset nothing here is read.

Core files first (markets, languages, launch); the feature files move here in slice CS4. Plan: `docs/MASTER-PLAN.md` 6.2.
