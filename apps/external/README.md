# external: days listed elsewhere: organisations' own calendars (R1b) and public-data sources

An approved nonprofit adds its own iCalendar address, and public-data sources (`providers.py`) add dated volunteer days of their own market. Both show on Find, under the Calendar month and in the country's `.ics` feed, marked as listed elsewhere. Switches: `enabled`, `nps_enabled`, `nycparks_enabled` in `data/external_feeds.json` (DRAFT).

- `netguard.py`: the safe fetch (https, public addresses, redirects re-checked, limits). `icsparse.py`: defensive reader. `importer.py`: refresh, withdraw, expire.
- `providers.py`: the registry of public-data sources (one module each: `nps.py`, `nycparks.py`); `config.providers_on()` keeps an instance to its own country. Sources and verdicts: `docs/opportunity-sources.md`.
- `matching.py`: links an organizer to a registered nonprofit on an exact name in the same country; `scrub` removes emails and phone numbers. No source description is stored.
- `services.py`: who may add, what is listed (M1), counts. `views.py`: the page `/o/<org>/manage/calendar/`. The card: `templates/external/_card.html` ("From <source>", link out, Log hours unverified).
- Kept apart: no other model points at `ExternalDay`; hours, levels, sign-ups and the L9 rule never read it. The launch gate may count it (`data/launch.json`).
- Change a limit or a switch: `data/external_feeds.json`. Daily run: `manage.py refresh_external_feeds` (public sources weekly; `--now` reads at once). Notes: `NOTES.md`.
