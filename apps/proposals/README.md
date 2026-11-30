# proposals: volunteer and business day proposals, hosted by a claimed nonprofit (EV1)

- Switch: `data/proposals.json` `enabled`, shipped OFF (legal items 602 to 608 in `docs/PLAN.md`). While off every page answers 404, nothing is asked at joining and no hide applies to new reports. The sandbox forces it ON (`data/sandbox/overrides.json`).
- `models.Proposal` is one proposed day (proposer, optional listed business, host nonprofit, the day's fields, the signed host statement with its version). `RiskAcceptance` is a participant's tick. `EventReport` is a report; the first one hides the day. No table holds a price or an amount: `tests/test_pages.py` fails if one appears.
- `rules.py`: who may propose (18+; an Active volunteer or a listed business team member; a cap on waiting proposals), and `check_join`, called by `events.services.join` and `events.roles.join_role`: a day that came from a proposal needs 18+ and a risk tick. Days without a proposal are never touched.
- `services.py`: `submit`, `withdraw`, `decide` (accepting calls `events.services.create`, so a proposal becomes an ordinary day under the nonprofit with its geofence, rotating code and coordinator verification), `accept_risk`, `report` and `restore`.
- Hiding: a report sets `Proposal.hidden` and cancels the day, so every list that filters on published drops it. `events.services.listed()` excludes hidden days always (not gated on the switch); `find()` shows one only to its host team and people already signed up, so their check-in and hours still work. Direct lookups (check-in code, kiosk, organiser pages) need a team role or a sign-up, and stay reachable for them.
- Wording: `texts.py` holds the host statement and risk statement as PLACEHOLDERS for Omer Hanegbi or Omri Siri; each acceptance stores the text version.

## Change recipes

- A new limit: add it to `data/proposals.json`, `config.py` (with its default) and the DRAFT line.
- Staff restore a hidden day in the admin (`Proposals`, action "Restore").
- Not built: editing a proposal before the host answers (the host edits the day after accepting), sponsor labels, events without a nonprofit host, minors, money.
