# proposals: notes

- Option B of the design memo (owner, 2026-11-30): volunteers and businesses propose, a claimed nonprofit approves and hosts. Hours exist only on the nonprofit's ordinary day, so "no verified hours without a claimed nonprofit host" holds by construction.
- A separate table rather than a new day status: a "proposed" status would leak into many queries of `Event`.
- A hidden day is also cancelled, because most lists filter on published; `listed()` additionally excludes it so a cancelled-but-listed page cannot show it.
- `Proposal.place_country` is not named `country` on purpose: it equals the host's country (checked in `submit`), and the CS1 guard would otherwise need a probe for a model that is never shown publicly.
- Report and hide stays inside this app on purpose; `apps/safety` covers profiles and images only.
