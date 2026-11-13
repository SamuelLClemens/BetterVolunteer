# apps/sponsors notes: what earlier slices left for the next one

Moved out of `docs/HANDOFF.md` on 2026-11-05 so that no session reads it at start. Open this file when a slice changes this feature, and add the notes for a new slice here, never to HANDOFF. Contract and recipes: `README.md`.

## Shipped
- sponsorship plans and plan choice (`feat/plans-page`)
- S1, revenue, built OFF (`feat/revenue`, additive `sponsors/0002_revenue`): Sponsored slots, ad-free membership, payment adapter with a fake provider only, aggregate counts. Switches `ads_enabled` and `adfree_enabled` in `data/revenue.json`, both false.

## Notes
- Sponsorship plans (D1 first part): `/plans/` (`pages:plans`) and `sponsors:choose` in `apps/sponsors`, `data/plans.json` (DRAFT, every price null, money wording is legal item 12); only the owner of a pending or approved business chooses (admins and staff read), each change adds a `SponsorshipChange` line, `plan_for(org)` returns a dict that also reads as attributes, colour tokens `--plan-*`; the site has no Open Graph tags yet, so none were added; not built: payment, `sponsors:plan` (post quota, Amplified by), logo rotation; strings are machine-translated into he only (T2 reviews). Owner decisions of 2026-10-25 are in docs/PLAN.md; the card check at `/v/` now shows the level only and the plans page says no business has joined yet (`launch_notice`). The landing page follows.

- Carried from L6a: `/plans/` shows the founding-partner offer (`pages/_offer.html`, one action for who is looking: the partner form for a visitor while sign-up is by invitation, Join as a business once it is open, Register a business, or Open your pledge for a team member) until any plan has a price: `catalog.prices_exist()`. `data/plans.json`, the four plans, `_plan.html`, `_viewer.html`, `plans.css` and the choose POST stay and show again the day a price is set (tests: `test_page.py` forces them with a fixture, `test_founding.py` holds the offer). The launch notice (no business has joined yet) still shows in the offer view. Nothing about price, customers or guarantees appears on the offer.

## See also
- `apps/orgs/NOTES.md`: the owner mock-ups (the plan box on the dashboard).

## Revenue audit (S1, 2026-11-13: what exists before the build)
- Built and live: `/plans/` and the choose POST (D1; prices null, founding offer until a price exists); the Donate page `/donate/` (rewards; benefits donated as saved choices, `DonateSetting` and `BenefitChoice`; money cannot be given, no payment field, no tax claim); Perks and the business pledge (G3, a 5% pledge, no money moves); the member discount card (G2).
- `BV_` environment switches: none for money, ads or donations (`BV_BACKUP_BUCKET`, `BV_CLAIM_BUCKET`, `BV_HOURS_REPORT`, `BV_IMAGE_BUCKET`, `BV_INVITE_ONLY`, `BV_LAUNCH_GATE_SECONDS`, `BV_NONPROFIT_OPEN`, `BV_REGISTRY_COUNTRIES`, `BV_WEBAUTHN_RP_ID`). The `data/*.json` flags are the other kind of switch.
- Legal: `docs/PLAN.md` items 7 (sponsor terms), 8 (charitable solicitation), 12 (sponsorship plans), 13 (entity), 32 (rewards and Donate). `docs/LEGAL-DECISIONS.md` has no item on ads, fees, tax or refunds.
- Missing before S1: any payment provider, any `Payment` or fee record, any ad slot or sponsor record, any ad-free status, VAT and sales-tax answers, refund terms, receipts.

## S1 (built OFF, `feat/revenue`)
- Sponsored slots (`sponsors/_slot.html`, tag `sponsor_slot` in `templatetags/sponsor_slots.py`): on the landing page (`pages/home.html`), the calendar list (`events/calendar.html`, list view) and nonprofit pages (`orgs/page.html`, nonprofits only). `ads.visible` draws one sponsor live today, in the visitor's market (`markets.of`), with the placement switched on, and with a cause the page has (nonprofit pages), or none; the one drawn least today goes first. `ads.count` adds one to `SponsorDay` (sponsor, placement, day). No cookie, no script, no parameter on the link, no per-person record.
- Ad-free membership (`adfree.py`, `AdFreeMembership`, one row per member, current while `ended_at` is empty; read by `adfree.is_ad_free`). Page `/ad-free/` and `/ad-free/start/` (`sponsors:adfree`, `sponsors:adfree_start`); 404 while `adfree_enabled` is false. The fee is `ad_free` in `data/plans.json` (price null until legal items 8, 12, 67 and 69). Continue shows only when a fee and a provider exist.
- Payment adapter (`payments.py`): `Provider` with `start(...)` returning a `Checkout` URL; `register` and `active`. Production registers nothing, so nothing can be paid. `payments.Payment` records a fee or a donation in minor units with `pending`, `paid` or `failed`. `adfree.record_paid` marks paid once and starts a fee's membership. `tests/fakes.py` is the only provider in tests.
- Donations: the `Payment` row of kind donation shares the record and the adapter. No donation route is built, the Donate page is unchanged and still says money cannot be given.
- Not built: a provider's confirmation endpoint (webhook), refunds, receipts, tax, a sponsor's own dashboard, image creatives, per-sponsor reports, a rotation of more than one sponsor per slot, a scheduled reset of counts (none is needed: counts are per day).
- Admin: `Sponsor` (staff create and change; the form checks https, known causes, dates and at least one placement for an active sponsor); `SponsorDay`, `AdFreeMembership` and `Payment` are read-only. The sponsor's count is never shown to the sponsor.
- Switch on for a local check: set `ads_enabled` and `adfree_enabled` to true in `data/revenue.json`, then restart the server. Turn both back to false before any pull request.
- Legal items for Omer Hanegbi or Omri Siri: 67 to 73 in `docs/PLAN.md`. Nothing is decided here.
- Tests: `tests/test_revenue.py` (draw, counts, ad-free, admin rules, fee, adapter, donation row), `tests/test_revenue_page.py` (slots on the three pages, nothing while off, markup without script or tracking, ad-free page). Strings are English only; `i18n.py extract sponsors` after a change to the wording.
