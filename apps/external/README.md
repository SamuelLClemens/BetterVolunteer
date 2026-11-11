# external — days listed from organisations' own calendars (R1b, OFF)

An approved nonprofit adds its own iCalendar address; its coming days show in Explore and Calendar for its market, marked as listed elsewhere. Switch: `enabled` in `data/external_feeds.json` (DRAFT, false).

- `netguard.py`: the safe fetch (https, public addresses, redirects re-checked, limits). `icsparse.py`: defensive reader. `importer.py`: refresh, withdraw, expire.
- `services.py`: who may add, what is listed, counts. `views.py`: the page `/o/<org>/manage/calendar/`.
- Kept apart: no other model points at `ExternalDay`; hours, levels, sign-ups and the L9 rule never read it. The launch gate may count it (`data/launch.json`).
- Change a limit or the switch: `data/external_feeds.json`. Daily run: `manage.py refresh_external_feeds`. Notes: `NOTES.md`.
