# apps/benefits notes: what earlier slices left for the next one

Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- G4a and G5 (backend of the offer inventory, the allocation engine and the append-only ledger; built OFF behind `enabled` in `data/benefits.json`; branch `feat/g4a-g5-benefits`). The G4 offers wall waits for B7a.
- Follow-up (branch `fix/benefits-admin-approve`, found after PR 179 merged): the admin's approve and decline actions are superuser-only (a staff user with only the view permission could approve and decline; measured, then fixed with `has_approve_permission` and `permissions=["approve"]`), and `inventory.problems` checks every field against its database column (probing PostgreSQL showed a 121-character title, a limit above 32,767 and a value too large for the ledger each raise `DataError`; the last would have stopped the daily run for every business). No page could reach either: no offer form exists yet.

## Verified (2026-11-24)
- SQLite: 64 benefit tests pass and the 3 threaded race tests are skipped (no row locks). With the sandbox tests: 96 passed, 3 skipped.
- PostgreSQL (local pgserver 16, recipe in the memory note bv-l7-local-postgres-and-registry): all 67 benefit tests pass, the 3 race tests included; the race tests passed 5 runs in a row.
- The race tests can fail: with the member and offer locks removed, one member racing themself got 8 units of 8 tries (limit 1), and one member racing across two offers got 6 of 6 (monthly cap 1). The many-members test still passed with no locks, because the database checks refuse a pool below zero; that is the intended second guard.
- Not verified: no page exists, so there is nothing to see at 375 px; the daily job is not scheduled anywhere outside the sandbox.

## Carried
- Who may approve: superusers only (`OfferAdmin.has_approve_permission`). A dedicated approve permission for other staff is a later choice. The service `inventory.approve` checks `is_staff` only, as the project's other staff rules do; a B7a staff page must use the same superuser or permission test as the admin.
- `engine.run` does not isolate offers: one offer that raises stops the day's run for the offers after it. The input limits remove the known causes; wrap each offer if a new one appears.
- B7a (or the G4 wall slice) builds the pages on top of these calls: `gate.offers_for(user, markets.of(request))` for the wall (logo chips, the sheet with issuer, value, terms and use-by), `engine.claim_offer` for Claim, `gate.held_for` ("Held for you until ...") and `gate.vouchers_for` (claimed units to show at the counter), and the business's own form calling `inventory.create` and `submit`. A refusal reason (for example `monthly_cap`, `early_access`, `benefits_safe`) is meant to become one plain sentence on the sheet.
- Recording a use: `engine.redeem(team_member, reservation)`. D3 (vouchers) decides how the member's unit is shown and scanned; reuse the Scan pattern of `apps/rewards/scan.py` (a short-lived signed code, never the member's name).
- G6 (Donate and the Community Pool): the `donated` balance, kind and reservation state exist already (held to donated); no service moves units there yet. The member's "Donate my benefits" switch and per-level choices (`apps/rewards/choices.py`) are not read by the engine yet: G6 decides what they do.
- G9 (business report): every number comes from the ledger lines (released, held, claimed, used, donated, returned) and the reservation rows; the floor of 10 members per cell applies.
- The benefits-safe setting has no page yet (PV1 or B7a): `gate.set_benefits_safe(user, on)`, with VISION section 8's plain note about gift cards and public benefit programmes.
- Before switching ON: schedule `manage.py allocate_benefits` once a day (go-live track: a Cloud Run job beside `bv-remind-days`); set the yearly cash cap per currency, or keep gift cards off; the owner decides items 154 to 157.
- Days, months and years are counted on the site's clock (UTC): a release day, the monthly claims and the yearly cash cap.
- The daily run reads each Active member with a few queries for every live offer. That is fine for a pilot; batch the reads before members reach the thousands.
- Strings: 24 model and admin labels were extracted (`i18n.py extract benefits`) and are untranslated in every draft language; they show only in the admin for now.
